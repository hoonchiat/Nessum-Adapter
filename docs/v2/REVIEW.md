# v2.0 Assumption Review

**Date:** 2026-11-30 · **Applies to:** v2.0 rev 0.3 ([spec](SPECIFICATION.md), [schematic set](../../hardware/v2/sheets/))

Every assumption in the repository was reviewed: the specs, the schematics and BOMs,
the factory tools and the Linux host files. For each one this records whether it holds,
the evidence, and what should change. Fixes marked **applied** are in the rev 0.3
schematic set. The rest are open, and each names what is needed to close it.

## Summary

Two assumptions were **wrong** and would have stopped the board working with stock Linux:

1. **R-E1: the in-kernel `asix` driver does not support AX88772C Reverse-RMII MAC-to-MAC.**
   - Kernels 6.1 and 6.6 (the TI SDK's) require a real PHY on the AX88772C's MDIO bus,
     and drive the carrier from it.
   - Option C's central "driverless, carrier always up" premise fails as drawn.
   - **Applied fix:** the AX88772C runs with its own PHY, linked PHY-to-PHY to a LAN8720AI
     RMII PHY in front of the MLKHN2601DM.
   - The MegaChips block diagram shows exactly that ("Ether PHY"), so the fix also settles M9.
2. **R-U1: devices behind a bus-powered hub get 100 mA each in Linux.**
   - The AX88772C and CP2102N descriptors must declare ≤ 100 mA, or Linux leaves them
     unconfigured (no `eth2`, no `/dev/nessum-mgmt`).
   - **Applied** as a configuration requirement (sheet 7). The factory station must also
     write and verify it (R-F1).

Smaller fixes applied:
- the TVS standoff (R-L1);
- a buck that tolerates low VBUS (R-P2);
- isolation and EMC requirements (R-L3, R-L4);
- CP2102N revision and GPIO configuration (R-U2, R-U3);
- industrial-grade parts (R-N8);
- in-circuit flash programming (R-N5);
- doc corrections for the v1 / option C text (R-F4).

**Still blocking:** M1/M2, whether the MLKHN2601DM can store the common key safely and
lock it. The review sharpens M1: the IC keeps its firmware in an external SPI flash
(U10), so a key stored there in clear could be read out by anyone (R-N1).

## How it was checked

| Source | Used for |
|---|---|
| Linux kernel source, tags **v6.1** and **v6.6** (`drivers/net/usb/asix_*.c`, `drivers/usb/core/hub.c`, `generic.c`) | R-E1, R-E5, R-U1 |
| MegaChips Gen4-BPL product brief and the Nessum Alliance chipset page | R-N1 to R-N8, R-L2, R-L5 |
| Distributor and vendor listings (via web search) for the AX88772C, USB2422 and CP2102N | packages, crystals, grades, end-of-life status |
| The repository itself | every TBD, placeholder and "assumed" in docs, code and BOMs |

**Not available:**
- the MLKHN2601DM datasheet (NDA);
- the AX88772C datasheet (ASIX registration);
- the full USB2422, CP2102N and LAN8720A datasheets (public, not yet downloaded).

IC pin numbers are therefore not on the sheets yet.

## Findings

Status: **Wrong** (disproved) · **Risk** (plausible failure) · **Open** (unverified) · **OK** (confirmed).

### Ethernet path and Linux

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-E1** | AX88772C in Reverse-RMII works with the in-kernel `asix` driver, carrier always up ([v1 spec §2, §7](../SPECIFICATION.md), [ALTERNATIVES](../ALTERNATIVES.md), option B/C sheets) | **Wrong** | `ax88772_bind()` → `ax88772_init_phy()`: `mdiobus_get_phy(priv->mdio, priv->phy_addr)` → `"Could not find PHY"`, `-ENODEV`. The carrier comes from that PHY through phylink. Same code in 6.1 and 6.6. | **Applied:** AX88772C internal PHY ↔ AC-coupled PHY-to-PHY ↔ LAN8720AI (U11) ↔ RMII ↔ MLKHN2601DM. Rejected alternatives: ASIX's out-of-tree driver (breaks "driverless"), or patching the kernel. |
| R-E2 | MLKHN2601DM RMII works MAC-to-MAC without a PHY (v2 M9) | **Resolved by R-E1** | The brief's block diagram connects the RMII MAC to an "Ether PHY" | U11 answers MDIO and sources the 50 MHz REF_CLK (nINTSEL = 0). Y2 50 MHz oscillator stays as a DNP option. |
| R-E3 | Two PHYs can be linked on the board without magnetics | **Risk** | Common practice with AC coupling. Drive types differ: the LAN8720A is current-mode; the AX88772C PHY type is not known. | **Applied:** C42–C45 100 nF coupling, R40–R47 49.9 Ω bias (DNP for a voltage-mode PHY). Validate link margin on the eval set-up. Fallback: a small dual 10/100 transformer between the PHYs. |
| R-E4 | Linux carrier reflects the Nessum link | **Open** (trade-off) | With PHY-to-PHY the carrier is the on-board link, up whenever the board is powered | Improvement: if the MegaChips firmware can drop the U11 link (MDIO power-down, or NESSUM_PHY_RST_N via R51) while the PLC link is down, the Linux carrier would follow Nessum. Ask with M5. |
| R-E5 | MAC sits at EEPROM byte offset 0x08, bytes in order (`optionc.LAYOUT`) | **OK (kernel)** | For 0b95:772b the driver sets `FLAG_EEPROM_MAC` and reads words 04h–06h. ethtool's EEPROM access maps word *i* to bytes 2*i*, 2*i*+1. | Comment updated in `optionc.py`. `LAYOUT_VERIFIED` stays false until the datasheet confirms no checksum word must change and where the power field is (R-F1). |

### USB, hub and power

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-U1** | The hub's children just work (not addressed anywhere) | **Wrong** | `hub.c`: a bus-powered hub gets `mA_per_port = unit_load` (100 mA). `generic.c` skips configurations whose `bMaxPower` exceeds that: "rejected … due to insufficient available bus power" | **Applied** (sheet 7): the AX88772C EEPROM and the CP2102N must declare ≤ 100 mA. The hub should declare the board total (~250–300 mA). The factory station must write and verify these (R-F1). |
| R-U2 | "CP2102N" (BOM) | **Fixed** | One distributor lists the A01 QFN-24 as end-of-life | **Applied:** CP2102N-A02-GQFN24 |
| R-U3 | CP2102N GPIO.0 drives NESSUM_RST_N (option C sheet) | **Risk** | GPIOs default to modem/RS-485 functions unless configured; a low or floating reset holds the Nessum IC off | **Applied:** R60 pull-up + C62 delay; one-time configuration (push-pull, reset state high) in the sheet 7 checklist. Open: the station must check it (R-F1). |
| R-U4 | USB2422 straps select non-removable ports and the default configuration | **Open** | The strap pins share functions (SUSP_IND/LOCAL_PWR/NON_REM0, SMBDATA/NON_REM1, SMBCLK/CFG_SEL0); the built-in default needs no external configuration | Straps R14–R17 drawn. Confirm values against USB2422 DS §2.5 before rev A. |
| R-U5 | USB-C receptacle on the adapter (v1 sheets) | **Open** | The form factor (Q6) was never decided | Kept USB-C sink (R1/R2). A USB-A plug variant just drops R1/R2. |
| R-P1 | Power "TBD, expected well inside the budget" | **Estimated** | Brief: MLKHN2601DM 0.27 W. PHY-to-PHY adds ~0.3 W (AX88772C PHY + LAN8720A). | ~1.2 W total ≈ 0.24 A from VBUS (sheet 1). Measure on first boards. |
| R-P2 | "Buck 5 V → 3.3 V ≥ 1 A" (unspecified) | **Fixed** | USB 2.0 allows VBUS down to 4.40 V at a low-power device; many 5 V bucks need ≥ 4.5 V | **Applied:** TLV62569 (2.5–5.5 V, 100 % duty). Risk: 6 V absolute maximum vs. hot-plug ringing; measure. Fallback TPS62162 (3–17 V). |
| R-P3 | 10 µF on VBUS (v1 sheets) | **OK, at the limit** | USB 2.0 limits VBUS capacitance at attach to 10 µF | C1 10 µF X5R (lower under DC bias) + C6 100 nF; don't add more on VBUS_F. |

### Line interface

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-L1** | TVS "36–40 V standoff" (v1 spec §6, sheets) | **Wrong at the low end** | 24 V AC +10 % = 26.4 V rms → 37.3 V peak, above a 36 V standoff | **Applied:** SMBJ40CA (40 V standoff). C3/C4 rated 100 V, above its ~65 V clamp. |
| R-L2 | AFE → transformer coupling "per vendor reference" | **Open** | The brief: line driver, band-pass filter and 800 Ω RX termination are on-chip; no reference schematic | Placeholder network R90–R93, C90/C91 (sheet 6). Replace with the MegaChips reference design (M8). |
| R-L3 | EMC: "stay out of amateur/broadcast bands, pre-compliance" | **Open** | The brief cites EN 50561-1, which covers in-home power-line PLC, not RS-485 pairs or 24 V wiring | Use the ×1 channel (2–28 MHz) and plan conducted emissions on the line port (CISPR 32 route) for the target region. Fit L4 (CM choke, DNP) if needed. |
| R-L4 | "Functional isolation" via T1 (no rating) | **Fixed** | Field wiring picks up surges and ground offsets | **Applied:** T1 ≥ 1.5 kV rms between windings, ≥ 2 mm creepage, copper-free slot under T1. |
| R-L5 | One board variant for both media | **Open** | Brief: 800 Ω RX "mainly used in daisy chain networks", 200 Ω "for free topology" | MLKHN2601DM (800 Ω) for RS-485 pairs. A MLKHN2501DM (200 Ω) BOM variant for free-topology 24 V wiring; confirm pin compatibility and mixing rules (M3). |
| R-L6 | Surge protection adequate for long runs | **Open** | No surge levels defined | D3 3-electrode GDT (DNP) drawn. Define IEC 61000-4-5 levels per installation class. |

### Nessum IC

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-N1** | The IC stores the network key non-readably (M1) | **Open, blocking** | The firmware lives in external U10; the chip has OTP + AES-GCM | Ask MegaChips: key in OTP, or encrypted with an OTP key? Test it: read U10 after programming and search it for the key. |
| **R-N2** | The key can be locked (M2) | **Open, blocking** | Brief lists JTAG and an "Ethernet & Serial Bridge" stack | The lock must cover UART, Ethernet-side management and JTAG, plus secure boot so a reflashed U10 can't bypass it. J4 debug pads are DNP. |
| R-N3 | Management goes over the UART (CP2102N) | **Open, improvement** | The software stack includes HTTPd, SNMP, TFTP, DHCP: the IC may be manageable over Ethernet | If the key and status can be handled over `eth2`, the CP2102N, hub and UART exposure could go. That saves cost and ~0.2 W, but the key lock must then hold on the Ethernet side (M4). |
| R-N4 | UART0 is the command interface | **Open** | The chip has three UARTs | Ask with M4. UART1 is routed to J4 for debug. |
| R-N5 | Firmware in U10 at production | **Fixed** | Needed by the 2–4 MB external flash | **Applied:** J3 pogo pads (SPI + reset hold), R63 keeps /CS high in reset, R64 clock series resistor. Alternative: pre-programmed flash. |
| R-N6 | Boot-mode straps | **Open** | No pinout | R65/R66 DNP placeholders |
| R-N7 | v1 (SC1320A) and v2 units interoperate (M6) | **Open** | Both IEEE 1901-2020, different vendors | Don't mix on one cable until confirmed |
| R-N8 | Operating temperature (never specified) | **Fixed in part** | MLKHN2601DM −40…+85 °C; AX88772CLF 0…70 °C | **Applied:** industrial grades (LAN8720AI, 93LC56C-I, W25Q32JV-IQ; specify USB2422-I). Open: the AX88772C industrial variant, and a temperature requirement in the spec. |

### Factory tooling and documentation

| ID | Assumption (where) | Status | Fix / improvement |
|---|---|---|---|
| R-F1 | The station only writes and verifies the MAC (`optionc.py`) | **Open** | Also write and verify the AX88772C power field (≤ 100 mA, R-U1) and that its PHY mode is internal (R-E1). Check the CP2102N configuration (power, GPIO). Needs the AX88772C EEPROM map (datasheet). |
| R-F2 | `LAYOUT_VERIFIED = False` blocks production | **Partly resolved** | The offset is confirmed by the kernel (R-E5). Flip it only after the datasheet check (checksum, power field). |
| R-F3 | No record of the Nessum firmware image per unit | **Open, improvement** | Log the U10 image version and hash next to the MAC and key fingerprint |
| R-F4 | v1 docs say Reverse-RMII gives a driverless port with carrier always up | **Wrong** | **Applied:** correction notes in the [v1 spec](../SPECIFICATION.md), [ALTERNATIVES](../ALTERNATIVES.md), README and `host/linux/options-bc/README.md` |
| R-A1 | Option A (RT1062) MAC-to-MAC to the Nessum IC | **Open** | If option A is revived for v2, it needs the same RMII PHY (or a confirmed MAC-to-MAC mode, M9) |
| R-D1 | "AES-128 assumed" (tools) | **OK for v2** | The brief confirms AES-128. Comments updated. |

## What changed in rev 0.3

- **New:** `hardware/v2/netlib.py` and `gen_board.py`. One model generates
  7 sheets (`hardware/v2/sheets/`), `bom-v2.csv`, `netlist-v2.csv`, and the A3 PDF
  (`schematic-v2.pdf`, via `make_pdf.sh`).
- **ERC on every run:** no single-connection nets, no unconnected parts, no duplicate
  designators. It caught R51 missing while the sheets were being drawn.
- **Superseded:** `hardware/v2/gen_v2.py` and `schematic-v2.svg` (the rev 0.1/0.2
  architecture sheet with Reverse-RMII). Removed.
- **Docs:** v2 spec updated (§1, §4–§8), with correction notes in the v1 documents.
  `optionc.py` and the tool comments updated.

## Next steps (in order)

1. **MegaChips:** M1/M2 (key storage and lock, incl. U10 and JTAG), M4 (management path,
   possibly over Ethernet), M8 (datasheet, reference design).
2. **Datasheets for pin numbers:**
   - USB2422, CP2102N-A02 and LAN8720AI are public; download them.
   - AX88772C: register with ASIX, or use the public copy cited in ALTERNATIVES.md.
   - With the AX88772C EEPROM map, close R-F1/R-F2 and add the power field to the
     factory station.
3. **Eval set-up:** MegaChips EVK + a LAN8720A board + an AX88772C board linked PHY-to-PHY
   (R-E3), on an AM62x with the stock kernel. Check `eth2` binds, the children configure
   behind the bus-powered hub (R-U1), and `iperf3` runs over a real RS-485 pair.
4. **Rev A:** pin numbers, footprints, the MegaChips coupling network (R-L2), surge levels
   (R-L6), temperature requirement (R-N8).
