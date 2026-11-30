"""Option C device backend: USB2422 hub + USB-Ethernet bridge + CP2102N + Nessum IC.

``--hw v1|v2`` (default v2) selects the board (docs/v2/SPECIFICATION.md):

* v1: Socionext SC1320A, ASIX AX88772C bridge (0b95:772b, asix driver);
* v2: MegaChips MLKHN2601DM, Microchip LAN9500Ai bridge (0424:9e00, smsc95xx driver).
  v2.0 rev 0.7 replaced the AX88772C, which exists only as a 0…70 °C part, so the board
  can meet −40…+70 °C (docs/v2/REVIEW.md R-T1).

Used by factory_program.py and factory_ui.py with ``--backend c``. Pieces:

* find_adapters(): locate adapters by USB topology. An adapter is a (non-root) hub
  with the board's bridge and a CP2102N (10c4:ea60) behind it, which works on blank,
  never-programmed units. The CP2102N's factory-unique USB serial number identifies
  the unit.
* EthtoolEeprom: reads and writes the bridge's EEPROM through the kernel's ethtool
  EEPROM ioctls (asix and smsc95xx both implement them). Standard library only, no
  ethtool binary needed. Writing needs root / CAP_NET_ADMIN.
* Bridge / MacEeprom: where each bridge keeps the MAC in its EEPROM. Both layouts are
  verified against the datasheet and the kernel driver (LAYOUT_VERIFIED, Bridge.verified;
  docs/v2/REVIEW.md R-E5, R-F2, R-T1). The gate stays for future layouts: while it is
  False the factory tools refuse to run unless ``--engineering`` is given.
* NessumIc / Sc1320aUart / Mlkhn2601Uart: the Nessum IC's key and lock operations
  over the CP2102N. **Neither command set is available yet** (v1 spec §9 S4; v2 spec
  M4), so both raise a clear error before any address is reserved.
* OptionCUnit: the per-unit operations factory_program.program_unit() drives.
"""

import ctypes
import fcntl
import glob
import os
import socket
import struct

import nessumctl

CP2102N_ID = ("10c4", "ea60")

# ---------------------------------------------------------------- bridges and EEPROM layouts
# AX88772C (v1) EEPROM (93C56, x16): MAC at words 04h-06h = byte offset 0x08, bytes in
# order. Verified (docs/v2/REVIEW.md R-E5, R-F2):
# * AX88772C datasheet V1.31, section 4 / Table 5: MAC Address 0 is the low byte of word
#   04h, MAC Address 5 the high byte of word 06h (4.1.3).
# * The EEPROM checksum (word 18h, low byte) = 0xFF - SUM(words 07h..0Eh): it does not
#   cover the MAC, so writing the MAC alone leaves a valid image valid.
# * Linux 6.1/6.6 asix: for 0b95:772b (FLAG_EEPROM_MAC) the driver reads words 04h-06h at
#   bind and writes them into the chip's node ID (AX_CMD_WRITE_NODE_ID) in its reset path,
#   so the MAC takes effect even on a blank image (ROM defaults, datasheet 4.2).
# * ethtool's EEPROM access maps word i to bytes 2i (low), 2i+1 (high).
#
# LAN9500Ai (v2, rev 0.7) EEPROM (93LC56A, x8): MAC at bytes 01h-06h, first octet at 01h.
# Verified (docs/v2/REVIEW.md R-T1):
# * LAN950x datasheet DS00001875D Table 5-57: 00h = A5h signature, 01h-06h MAC
#   (01h = MAC[7:0], the first octet; ADDRL byte order, section 7.4.3), 09h config flags.
# * Linux 6.6 smsc95xx: smsc95xx_init_mac_address() reads EEPROM_MAC_OFFSET (0x01), six
#   bytes, at bind, with no signature check; an invalid address falls back to a random
#   one. smsc95xx_reset() then writes it to ADDRL/ADDRH. ethtool EEPROM: 512 bytes, magic
#   LAN95XX_EEPROM_MAGIC (0x9500), reported by GEEPROM.
# * The station writes only bytes 01h-06h. Byte 00h stays blank (not A5h), so the chip
#   skips autoload and uses its hardware defaults and straps (self-powered by the PWR_SEL
#   strap, R33); the driver still finds the MAC at 01h.
LAYOUT_VERIFIED = True   # global gate on top of Bridge.verified


class Bridge:
    """The USB-Ethernet bridge of a hardware version: USB ID, driver, EEPROM MAC layout."""

    def __init__(self, name, usb_id, driver, layout, verified=True):
        self.name, self.usb_id, self.driver = name, usb_id, driver
        self.layout, self.verified = layout, verified

    def eeprom(self, eeprom):
        return MacEeprom(eeprom, self.layout, self.name)


AX88772C = Bridge("AX88772C", ("0b95", "772b"), "asix", {"mac_offset": 0x08, "mac_byte_order": "as-is"})
LAN9500A = Bridge("LAN9500Ai", ("0424", "9e00"), "smsc95xx", {"mac_offset": 0x01, "mac_byte_order": "as-is"})
AX88772C_ID = AX88772C.usb_id
LAN9500A_ID = LAN9500A.usb_id
LAYOUT = AX88772C.layout   # v1 layout (kept for callers of Ax88772cEeprom)

SC1320A_PENDING = ("SC1320A UART command set not available yet (spec §9 S4): implement "
                   "Sc1320aUart in host/tools/optionc.py once Socionext provides it")
MLKHN2601_PENDING = ("MLKHN2601DM UART command set not available yet (docs/v2/SPECIFICATION.md M4): "
                     "implement Mlkhn2601Uart in host/tools/optionc.py once MegaChips provides it")


class NotReady(RuntimeError):
    """The backend cannot program units yet (checked before any address is reserved)."""


class UnitError(RuntimeError):
    """A programming or verification step failed on this unit."""


# ---------------------------------------------------------------- discovery
class Adapter:
    def __init__(self, hub, eth, cp, iface, tty, serial):
        self.hub, self.eth, self.cp = hub, eth, cp    # sysfs paths of the USB devices
        self.iface, self.tty, self.serial = iface, tty, serial

    def describe(self):
        return f"hub {os.path.basename(self.hub)}: {self.iface or '?'} + {self.tty or '?'} (serial {self.serial})"


def _read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def _usb_id(path):
    return _read(os.path.join(path, "idVendor")), _read(os.path.join(path, "idProduct"))


def find_adapters(sysfs="/sys", bridge=None):
    """All option C adapters currently plugged in, found by USB topology.
    bridge: the board's USB-Ethernet bridge (default: that of HW_DEFAULT)."""
    bridge = bridge or BRIDGES[HW_DEFAULT]
    base = os.path.join(sysfs, "bus", "usb", "devices")
    try:
        names = sorted(os.listdir(base))
    except OSError:
        return []
    children = {}
    for name in names:
        if ":" in name:  # interfaces, not devices
            continue
        real = os.path.realpath(os.path.join(base, name))
        if _usb_id(real)[0] is None:
            continue
        parent = os.path.dirname(real)
        if os.path.basename(parent).startswith("usb") or _usb_id(parent)[0] is None:
            continue  # root-hub ports or no parent hub: not an on-board adapter hub
        children.setdefault(parent, []).append(real)
    adapters = []
    for hub, devs in sorted(children.items()):
        eth = [d for d in devs if _usb_id(d) == bridge.usb_id]
        cp = [d for d in devs if _usb_id(d) == CP2102N_ID]
        if len(eth) != 1 or len(cp) != 1:
            continue
        nets = sorted(glob.glob(os.path.join(eth[0], "*:*", "net", "*")))
        ttys = sorted(glob.glob(os.path.join(cp[0], "*:*", "ttyUSB*")))
        adapters.append(Adapter(
            hub, eth[0], cp[0],
            os.path.basename(nets[0]) if nets else None,
            "/dev/" + os.path.basename(ttys[0]) if ttys else None,
            _read(os.path.join(cp[0], "serial")) or _read(os.path.join(eth[0], "serial"))))
    return adapters


def applied_mac(adapter):
    """The MAC the kernel reports for the adapter's interface (after re-enumeration)."""
    for path in sorted(glob.glob(os.path.join(adapter.eth, "*:*", "net", "*", "address"))):
        return (_read(path) or "").lower() or None
    return None


# ---------------------------------------------------------------- bridge EEPROM
SIOCETHTOOL = 0x8946
ETHTOOL_GEEPROM = 0x0B
ETHTOOL_SEEPROM = 0x0C
IFREQ_SIZE = 40  # sizeof(struct ifreq) on 64-bit Linux (arm64, x86-64)


def pack_ifreq(iface, data_addr):
    """struct ifreq with ifr_name and ifr_data (pointer to struct ethtool_eeprom)."""
    name = iface.encode()
    if len(name) >= 16:
        raise ValueError(f"interface name too long: {iface}")
    raw = struct.pack("16sP", name, data_addr)
    return bytearray(raw + bytes(max(0, IFREQ_SIZE - len(raw))))


class EthtoolEeprom:
    """EEPROM access via SIOCETHTOOL (ETHTOOL_GEEPROM / ETHTOOL_SEEPROM)."""

    def __init__(self, iface):
        self.iface = iface
        self.magic = None

    def _ioctl(self, cmd, offset, length, data=None):
        buf = ctypes.create_string_buffer(16 + length)
        struct.pack_into("IIII", buf, 0, cmd, self.magic or 0, offset, length)
        if data is not None:
            ctypes.memmove(ctypes.addressof(buf) + 16, bytes(data), length)
        ifr = pack_ifreq(self.iface, ctypes.addressof(buf))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            fcntl.ioctl(s.fileno(), SIOCETHTOOL, ifr)
        magic = struct.unpack_from("I", buf, 4)[0]
        return buf.raw[16:16 + length], magic

    def read(self, offset, length):
        data, magic = self._ioctl(ETHTOOL_GEEPROM, offset, length)
        self.magic = magic  # the driver reports the magic SEEPROM expects
        return data

    def write(self, offset, data):
        if self.magic is None:
            self.read(0, 2)
        try:
            self._ioctl(ETHTOOL_SEEPROM, offset, len(data), data)
        except PermissionError:
            raise UnitError("EEPROM write needs root (CAP_NET_ADMIN)") from None


def _mac_bytes(mac):
    return bytes.fromhex(mac.replace(":", ""))


class MacEeprom:
    """The MAC field of a bridge EEPROM (layout: mac_offset, mac_byte_order)."""

    def __init__(self, eeprom, layout, name="bridge"):
        self.eeprom = eeprom
        self.layout = layout
        self.name = name

    def _order(self, b):
        if self.layout.get("mac_byte_order") == "word-swapped":
            return bytes(x for i in range(0, 6, 2) for x in (b[i + 1], b[i]))
        return bytes(b)

    def read_mac(self):
        """The MAC stored in the EEPROM, or None for a blank/invalid entry."""
        b = self._order(self.eeprom.read(self.layout["mac_offset"], 6))
        mac = ":".join(f"{x:02x}" for x in b)
        try:
            return nessumctl.parse_mac(mac)
        except nessumctl.MacError:
            return None  # blank (ff..ff / 00..00) or not a unicast address

    def write_mac(self, mac):
        want = self._order(_mac_bytes(mac))
        self.eeprom.write(self.layout["mac_offset"], want)
        got = self.eeprom.read(self.layout["mac_offset"], 6)
        if bytes(got) != want:
            raise UnitError(f"{self.name} EEPROM read-back mismatch at 0x{self.layout['mac_offset']:02x}: "
                            f"{bytes(got).hex()} != {want.hex()}")


class Ax88772cEeprom(MacEeprom):
    def __init__(self, eeprom, layout=None):
        super().__init__(eeprom, layout or AX88772C.layout, AX88772C.name)


class Lan9500aEeprom(MacEeprom):
    def __init__(self, eeprom, layout=None):
        super().__init__(eeprom, layout or LAN9500A.layout, LAN9500A.name)


# ---------------------------------------------------------------- Nessum IC
class NessumIc:
    """Operations the factory needs from the Nessum IC. The key is never read back.

    key_matches() must verify the key WITHOUT reading it back: a fingerprint or
    challenge command if the IC offers one, or otherwise a functional test (for
    example the unit joining a golden node on the station that holds the common key).
    """

    def version(self):
        raise NotImplementedError

    def is_locked(self):
        raise NotImplementedError

    def set_key(self, key):
        raise NotImplementedError

    def key_matches(self, key):
        raise NotImplementedError

    def lock(self):
        raise NotImplementedError

    def close(self):
        pass


class Sc1320aUart(NessumIc):
    """SC1320A over /dev/ttyUSB* (CP2102N). Waiting for the command set (spec S4)."""

    def __init__(self, tty):
        self.tty = tty

    def _pending(self, *args):
        raise NotReady(SC1320A_PENDING)

    version = is_locked = set_key = key_matches = lock = _pending


class Mlkhn2601Uart(NessumIc):
    """MegaChips MLKHN2601DM (v2.0) over /dev/ttyUSB* (CP2102N). The chip has three
    UARTs (Gen4-BPL brief); waiting for the command set and which UART (v2 spec M4)."""

    def __init__(self, tty):
        self.tty = tty

    def _pending(self, *args):
        raise NotReady(MLKHN2601_PENDING)

    version = is_locked = set_key = key_matches = lock = _pending


# Hardware version -> the Nessum IC and the USB-Ethernet bridge on that board.
NESSUM_ICS = {"v1": Sc1320aUart, "v2": Mlkhn2601Uart}
BRIDGES = {"v1": AX88772C, "v2": LAN9500A}
HW_DEFAULT = "v2"


# ---------------------------------------------------------------- per-unit operations
class OptionCUnit:
    """One plugged-in option C adapter, driven by factory_program.program_unit()."""

    # The MAC only takes effect after a power cycle, so it is not revealed (no label)
    # until the station has verified it after the re-plug.
    verify_after_replug = True

    def __init__(self, adapter, eeprom, nessum, engineering=False, bridge=None):
        self.adapter = adapter
        self.bridge = bridge or BRIDGES[HW_DEFAULT]
        self.mac_eeprom = self.bridge.eeprom(eeprom)
        self.nessum = nessum
        self.engineering = engineering

    def identify(self):
        b = self.bridge
        if not (LAYOUT_VERIFIED and b.verified) and not self.engineering:
            raise NotReady(f"{b.name} EEPROM layout not verified against the datasheet "
                           "(optionc.LAYOUT_VERIFIED); use --engineering for engineering units only")
        if not self.adapter.iface:
            raise NotReady(f"{b.name} has no network interface ({b.driver} driver not bound?)")
        self.nessum.version()  # fails early (before reserving a MAC) if the IC is unusable
        return {"serial": self.adapter.serial or "?", "programmed": self.mac_eeprom.read_mac(),
                "locked": bool(self.nessum.is_locked())}

    def write_mac(self, mac):
        self.mac_eeprom.write_mac(mac)

    def write_key(self, key):
        self.nessum.set_key(key)
        if not self.nessum.key_matches(key):
            raise UnitError("network key verification failed after write")

    def lock(self):
        self.nessum.lock()
        if not self.nessum.is_locked():
            raise UnitError("Nessum IC lock did not take effect")

    def finish(self):
        return "unplug and replug the adapter to apply and verify the MAC"

    def close(self):
        self.nessum.close()


class BackendC:
    """Station backend for option C (used by factory_program.py and factory_ui.py)."""

    name = "c"

    def __init__(self, sysfs="/sys", engineering=False, eeprom_factory=EthtoolEeprom,
                 nessum_factory=None, hw=HW_DEFAULT):
        if hw not in NESSUM_ICS:
            raise ValueError(f"unknown hardware version {hw!r} (choose from {', '.join(NESSUM_ICS)})")
        self.sysfs = sysfs
        self.engineering = engineering
        self.hw = hw
        self.bridge = BRIDGES[hw]
        self.eeprom_factory = eeprom_factory
        self.nessum_factory = nessum_factory or NESSUM_ICS[hw]

    def warnings(self):
        w = []
        if not (LAYOUT_VERIFIED and self.bridge.verified):
            w.append(f"OPTION C: {self.bridge.name} EEPROM layout unverified"
                     + (" (engineering mode)" if self.engineering else " - production blocked"))
        return w

    def describe(self):
        found = find_adapters(self.sysfs, self.bridge)
        if len(found) == 1:
            return found[0].describe()
        return f"{len(found)} option C adapters found"

    def present(self):
        return bool(find_adapters(self.sysfs, self.bridge))

    def peek_serial(self):
        found = find_adapters(self.sysfs, self.bridge)
        return found[0].serial if len(found) == 1 else None

    def open_unit(self):
        found = find_adapters(self.sysfs, self.bridge)
        if len(found) != 1:
            raise NotReady(f"plug in exactly one adapter (found {len(found)})")
        a = found[0]
        if not a.tty:
            raise NotReady("CP2102N has no serial port (cp210x driver not bound?)")
        return OptionCUnit(a, self.eeprom_factory(a.iface) if a.iface else None,
                           self.nessum_factory(a.tty), self.engineering, self.bridge)

    def applied_mac(self, serial):
        for a in find_adapters(self.sysfs, self.bridge):
            if a.serial == serial:
                return applied_mac(a)
        return None
