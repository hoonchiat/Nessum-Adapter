"""Netlist-aware drawing layer for the v2.0 schematic set (on top of hardware/schlib.py).

Every symbol drawn through this module is also recorded as a part with pin -> net
connections. The sheets, the BOM and the netlist therefore come from one model,
and erc() checks the model before anything is written.

Connections are made by net name (label-based schematic): each IC pin ends in a
flag naming its net, so a net connects across sheets wherever the same name
appears. Power nets get red flags or a power symbol, GND a ground symbol or a dark
flag, and "NC" a cross.

Pin numbers: every IC entry is (name, net, pins), pins being the datasheet pin
number(s) as a string ("1", "15, 22, 37, 48", "28-35", "EP"). The netlist is keyed by
pin number, and erc() checks that each numbered IC lists every one of its pins exactly
once (connected or NC). The only exception is the MLKHN2601DM, whose pinout is under
NDA: its entries are (name, net) and it is reported as a functional symbol.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import schlib as S  # noqa: E402

POWER_NETS = {"VBUS", "+5V", "VPRI", "+3V3", "+3V3_ETH_A", "+3V3_PHY_A", "+3V3_NS_A", "NS_1V8", "NS_0V9",
              "ETH_VCORE", "ETH_VPLL", "ETH_VUSBPLL", "PHY_VDDCR", "HUB_CRFILT", "HUB_PLLFILT"}
GROUND_NETS = {"GND", "PGND", "CHASSIS"}
# Nets that must never be DC-connected to the host GND (field side of the isolation barrier).
FIELD_NETS = {"PGND", "VPRI", "LINE_A", "LINE_B"}
DNP_RED = "#b3261e"


class Part:
    def __init__(self, ref, value, package, function, fitted=True, note="", sheet=""):
        self.ref, self.value, self.package, self.function = ref, value, package, function
        self.fitted, self.note, self.sheet = fitted, note, sheet
        self.pins = {}          # pin -> net
        self.pin_names = {}     # pin number -> datasheet pin name
        self.pin_count = None   # numbered ICs: pins 1..pin_count (+ "EP") must all be listed
        self.ep = False
        self.functional = False  # symbol without datasheet pin numbers (NDA)
        self.datasheet = ""
        self.barrier = False     # crosses the isolation barrier on purpose (T1, T2, Y-cap, GDT)


class Design:
    def __init__(self):
        self.parts = {}
        self.sheet = ""

    def part(self, ref, value, package, function, fitted=True, note=""):
        if ref in self.parts:
            raise ValueError(f"duplicate reference designator {ref}")
        p = Part(ref, value, package, function, fitted, note, self.sheet)
        self.parts[ref] = p
        return p

    def connect(self, ref, pin, net, name=None):
        p = self.parts[ref]
        if pin in p.pins and p.pins[pin] != net:
            raise ValueError(f"{ref}.{pin} connected to both {p.pins[pin]} and {net}")
        p.pins[pin] = net
        if name:
            p.pin_names[pin] = name

    # ------------------------------------------------------------------ checks / output
    def nets(self):
        nets = {}
        for p in self.parts.values():
            for pin, net in p.pins.items():
                if net != "NC":
                    nets.setdefault(net, []).append((p.ref, pin))
        return nets

    def erc(self):
        """Electrical-rule checks on the model. Returns a list of error strings."""
        errors = []
        for net, members in sorted(self.nets().items()):
            if len(members) < 2:
                errors.append(f"net {net} has only one connection ({members[0][0]}.{members[0][1]})")
        for p in self.parts.values():
            if not p.pins and not p.ref.startswith(("H", "FID")):
                errors.append(f"{p.ref} has no connections")
        for net in ("+3V3", "GND"):
            if net not in self.nets():
                errors.append(f"missing power net {net}")
        errors += self.isolation_errors()
        for p in self.parts.values():
            if p.pin_count is None:
                continue
            want = {str(i) for i in range(1, p.pin_count + 1)} | ({"EP"} if p.ep else set())
            have = set(p.pins)
            if want - have:
                errors.append(f"{p.ref} ({p.value}): pins not on the symbol: {_fmt_pins(want - have)}")
            if have - want:
                errors.append(f"{p.ref} ({p.value}): pins outside the package: {_fmt_pins(have - want)}")
        return errors

    def barrier(self, *refs):
        for r in refs:
            self.parts[r].barrier = True

    def isolation_errors(self):
        """Nets joined by any part that is not a barrier part form one domain. The host
        domain (GND) must not reach any FIELD_NETS net."""
        parent = {}

        def find(n):
            parent.setdefault(n, n)
            while parent[n] != n:
                parent[n] = parent[parent[n]]
                n = parent[n]
            return n

        for p in self.parts.values():
            nets = [n for n in p.pins.values() if n != "NC"]
            for n in nets:
                find(n)
            if p.barrier:
                continue
            for n in nets[1:]:
                parent[find(n)] = find(nets[0])
        if "GND" not in parent:
            return []
        host = find("GND")
        return [f"isolation: field net {n} is DC-connected to the host GND"
                for n in sorted(FIELD_NETS) if n in parent and find(n) == host]

    def functional_parts(self):
        return [p.ref for p in self.parts.values() if p.functional]

    def write_pins(self, path):
        """Pin table of every numbered IC: ref, pin, datasheet name, net, datasheet."""
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["ref", "value", "pin", "pin_name", "net", "datasheet"])
            for p in sorted(self.parts.values(), key=lambda p: _ref_key(p.ref)):
                if p.pin_count is None:
                    continue
                for pin in sorted(p.pins, key=_pin_key):
                    w.writerow([p.ref, p.value, pin, p.pin_names.get(pin, ""), p.pins[pin], p.datasheet])
        print(f"wrote {path}")

    def write_bom(self, path, mpn_for=None):
        """One line per group of identical parts (value, package, function, fitted, note).
        mpn_for(part) -> (manufacturer, mpn, alternate, status) adds the sourcing columns."""
        groups = {}
        for p in self.parts.values():
            key = (p.value, p.package, p.function, p.fitted, p.note)
            groups.setdefault(key, []).append(p)
        rows = []
        for (value, package, function, fitted, note), parts in groups.items():
            parts.sort(key=lambda p: _ref_key(p.ref))
            src = mpn_for(parts[0]) if mpn_for else None
            row = [", ".join(p.ref for p in parts), len(parts), value, package, function,
                   "yes" if fitted else "DNP"]
            if mpn_for:
                row += list(src)
            rows.append(row + [note])
        rows.sort(key=lambda r: _ref_key(r[0].split(",")[0]))
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            head = ["refs", "qty", "value", "package", "function", "fitted"]
            if mpn_for:
                head += ["manufacturer", "mpn", "alternate", "status"]
            w.writerow(head + ["notes"])
            w.writerows(rows)
        print(f"wrote {path}")

    def write_purchase(self, path, mpn_for, skip_status=("PCB",), last_status=("TBD",)):
        """Purchasing view: one line per manufacturer part number, fitted parts only.
        Parts whose status is in skip_status (copper features) are left out; lines whose
        status is in last_status (no part chosen yet) go to the end."""
        lines = {}
        for p in self.parts.values():
            if not p.fitted:
                continue
            mfr, mpn, alt, status = mpn_for(p)
            if status in skip_status:
                continue
            desc = f"{p.value}, {p.package}"
            key = (mfr, mpn, status, "" if mpn else desc)
            e = lines.setdefault(key, {"refs": [], "desc": desc, "alt": alt})
            e["refs"].append(p.ref)
        rows = []
        for (mfr, mpn, status, _), e in lines.items():
            e["refs"].sort(key=_ref_key)
            rows.append([mfr, mpn, len(e["refs"]), e["desc"], e["alt"], status, ", ".join(e["refs"])])
        rows.sort(key=lambda r: (r[5] in last_status, _ref_key(r[6].split(",")[0])))
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["manufacturer", "mpn", "qty_per_board", "description", "alternate", "status", "refs"])
            w.writerows(rows)
        print(f"wrote {path}")

    def write_netlist(self, path):
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["net", "ref", "pin", "pin_name"])
            for net, members in sorted(self.nets().items()):
                for ref, pin in sorted(members, key=lambda m: (_ref_key(m[0]), _pin_key(m[1]))):
                    w.writerow([net, ref, pin, self.parts[ref].pin_names.get(pin, "")])
            for p in sorted(self.parts.values(), key=lambda p: _ref_key(p.ref)):
                for pin in sorted(p.pins, key=_pin_key):
                    if p.pins[pin] == "NC":
                        w.writerow(["NC", p.ref, pin, p.pin_names.get(pin, "")])
        print(f"wrote {path}")


def _ref_key(ref):
    ref = ref.strip()
    head = ref.rstrip("0123456789")
    num = ref[len(head):]
    return (head, int(num) if num else 0)


def _pin_key(pin):
    head = pin.rstrip("0123456789")
    num = pin[len(head):]
    return (head != "", head, int(num) if num else 0)


def _fmt_pins(pins):
    return ", ".join(sorted(pins, key=_pin_key))


def expand_pins(spec):
    """'15, 22, 37' -> ['15', '22', '37']; '28-35' -> 28..35; 'S1-S4' -> S1..S4; 'A4 A9' -> both."""
    out = []
    for tok in spec.replace(",", " ").split():
        if "-" in tok:
            a, b = tok.split("-", 1)
            ha, hb = a.rstrip("0123456789"), b.rstrip("0123456789")
            if ha != hb or not a[len(ha):] or not b[len(hb):]:
                raise ValueError(f"bad pin range {tok!r}")
            out += [f"{ha}{i}" for i in range(int(a[len(ha):]), int(b[len(hb):]) + 1)]
        else:
            out.append(tok)
    return out


D = Design()


# ---------------------------------------------------------------------- flags
def flag(x, y, net, side="left"):
    """Net flag at (x, y). Colour by net type."""
    if net == "NC":
        S.line(x - 5, y - 5, x + 5, y + 5, color=S.INK, width=1.6)
        S.line(x - 5, y + 5, x + 5, y - 5, color=S.INK, width=1.6)
        return
    if net in POWER_NETS:
        fill, stroke, ink = "#fdecea", S.PWR, S.PWR
    elif net in GROUND_NETS:
        fill, stroke, ink = "#ececec", S.INK, S.INK
    else:
        fill, stroke, ink = S.LABEL_FILL, S.WIRE, "#123f6b"
    w = 7.2 * len(net) + 16
    if side == "left":
        pts = [(x, y), (x - 8, y - 9), (x - w, y - 9), (x - w, y + 9), (x - 8, y + 9)]
        tx, anchor = x - 12, "end"
    else:
        pts = [(x, y), (x + 8, y - 9), (x + w, y - 9), (x + w, y + 9), (x + 8, y + 9)]
        tx, anchor = x + 12, "start"
    p = " ".join(f"{a},{b}" for a, b in pts)
    S.emit(f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="1.2"/>')
    S.text(tx, y + 4, net, size=11, anchor=anchor, fill=ink, weight="bold" if net in POWER_NETS else "normal")


def terminal(pt, net, direction, side="right"):
    """Finish a passive's terminal at pt. direction: up/down/left/right (away from the part)."""
    x, y = pt
    if direction == "up" and net in POWER_NETS | {"+3V3"}:
        S.pwr(x, y, net)
        return
    if direction == "down" and net == "GND":
        S.gnd(x, y)
        return
    if direction in ("up", "down"):
        y2 = y - 12 if direction == "up" else y + 12
        S.line(x, y, x, y2, color=S.WIRE)
        flag(x, y2, net, side)
    else:
        flag(x, y, net, "left" if direction == "left" else "right")


def dnp_mark(x, y):
    S.text(x, y, "DNP", size=10, weight="bold", fill=DNP_RED)


# ---------------------------------------------------------------------- parts
def _num_w(s):
    return 5.8 * len(s) + 8


def chip(x, y, w, ref, value, package, function, left, right, fitted=True, note="", name=None,
         bottom_note=None, pins=None, ep=False, datasheet=""):
    """IC symbol. left/right: lists of (name, net, pin_numbers) or None for a gap.

    pins: package pin count; with it, every pin 1..pins (and "EP" if ep) must appear
    exactly once. Entries without numbers, (name, net), mark a functional symbol (NDA).
    Returns (part, height)."""
    p = D.part(ref, value, package, function, fitted, note)
    p.pin_count, p.ep, p.datasheet = pins, ep, datasheet
    entries = [(e, "left", i) for i, e in enumerate(left)] + [(e, "right", i) for i, e in enumerate(right)]
    numbered = [e for e, _, _ in entries if e and len(e) > 2]
    if numbered and len(numbered) != sum(1 for e, _, _ in entries if e):
        raise ValueError(f"{ref}: mix of numbered and unnumbered pins")
    p.functional = not numbered
    if pins is not None and p.functional:
        raise ValueError(f"{ref}: pin count given but no pin numbers")
    stub = {side: max([S.STUB] + [_num_w(e[2]) for e, sd, _ in entries if e and len(e) > 2 and sd == side])
            for side in ("left", "right")}
    rows = max(len(left), len(right))
    h = rows * S.PITCH + 36
    S.rect(x, y, w, h, fill=S.IC_FILL, width=2, rx=4)
    S.text(x + w / 2, y - 22, ref, size=15, anchor="middle", weight="bold")
    S.text(x + w / 2, y - 7, name or value, size=12, anchor="middle", fill=S.MUTED)
    seen = set()
    for e, side, i in entries:
        if not e:
            continue
        pname, net = e[0], e[1]
        py = y + 30 + i * S.PITCH
        L = stub[side]
        if side == "left":
            S.line(x - L, py, x, py, color=S.INK, width=1.4)
            S.text(x + 6, py + 4, pname, size=11)
            end = (x - L, py)
        else:
            S.line(x + w, py, x + w + L, py, color=S.INK, width=1.4)
            S.text(x + w - 6, py + 4, pname, size=11, anchor="end")
            end = (x + w + L, py)
        if len(e) > 2:
            nums = expand_pins(e[2])
            for n in nums:
                if n in seen:
                    raise ValueError(f"{ref}: pin {n} listed twice")
                seen.add(n)
                D.connect(ref, n, net, pname)
            if side == "left":
                S.text(x - 4, py - 4, e[2], size=9, anchor="end", fill=S.MUTED)
            else:
                S.text(x + w + 4, py - 4, e[2], size=9, fill=S.MUTED)
        else:
            D.connect(ref, pname, net, pname)
        flag(*end, net, side)
    if bottom_note:
        S.text(x + w / 2, y + h + 36, bottom_note, size=10, anchor="middle", fill=S.MUTED)
    if not fitted:
        dnp_mark(x + w - 30, y - 22)
    return p, h


def two(kind, x, y, ref, value, package, function, net_a, net_b, vertical=True, fitted=True, note="",
        side_a="right", side_b="right", pins=("1", "2"), term_a=True, term_b=True):
    """Two-terminal part. Vertical: a = top, b = bottom. Horizontal: a = left, b = right.
    term_a/term_b=False leaves that end bare (for a wire drawn by series())."""
    D.part(ref, value, package, function, fitted, note)
    label = value if fitted else value + " DNP"
    if kind == "R":
        a, b = S.res(x, y, ref, label, vertical=vertical)
    elif kind == "C":
        a, b = S.cap(x, y, ref, label, vertical=vertical)
    elif kind == "L":
        a, b = S.inductor(x, y, ref, label)
        vertical = False
    elif kind == "FB":
        a, b = S.ferrite(x, y, ref, label)
        vertical = False
    elif kind == "F":
        a, b = S.ptc(x, y, ref, label)
        vertical = False
    elif kind == "LED":
        a, b = S.led(x, y, ref, label)
        vertical = True
        pins = ("A", "K")
    elif kind == "TVS":
        a, b = S.tvs_bidir(x, y, ref, label)
        vertical = True
    elif kind in ("D", "Z", "SD"):
        if pins == ("1", "2"):
            pins = ("A", "K")
        a, b = _diode(x, y, ref, label, vertical, kind, cathode_first=pins[0] == "K")
    elif kind == "CP":
        a, b = S.cap(x, y, ref, label, vertical=vertical)
        S.text(a[0] - 12, a[1] + 12, "+", size=12, weight="bold")
        pins = ("+", "-")
    else:
        raise ValueError(kind)
    D.connect(ref, pins[0], net_a)
    D.connect(ref, pins[1], net_b)
    if vertical:
        if term_a:
            terminal(a, net_a, "up", side_a)
        if term_b:
            terminal(b, net_b, "down", side_b)
    else:
        if term_a:
            terminal(a, net_a, "left")
        if term_b:
            terminal(b, net_b, "right")
    return a, b


def _diode(x, y, ref, val, vertical, kind, cathode_first=False):
    """Diode between two terminals 40 px apart. kind: D (plain), SD (Schottky), Z (Zener).
    The bar (cathode) is at the first terminal if cathode_first, else at the second."""
    def bar_marks(bx, by, horiz):
        # small hooks on the bar for Schottky / Zener
        if kind == "SD":
            if horiz:
                S.line(bx, by - 8, bx + 4, by - 8, color=S.INK, width=1.6)
                S.line(bx, by + 8, bx - 4, by + 8, color=S.INK, width=1.6)
            else:
                S.line(bx - 8, by, bx - 8, by - 4, color=S.INK, width=1.6)
                S.line(bx + 8, by, bx + 8, by + 4, color=S.INK, width=1.6)
        elif kind == "Z":
            if horiz:
                S.line(bx, by - 8, bx - 4, by - 11, color=S.INK, width=1.6)
                S.line(bx, by + 8, bx + 4, by + 11, color=S.INK, width=1.6)
            else:
                S.line(bx - 8, by, bx - 11, by + 4, color=S.INK, width=1.6)
                S.line(bx + 8, by, bx + 11, by - 4, color=S.INK, width=1.6)

    if vertical:
        S.line(x, y - 20, x, y - 8, color=S.INK)
        S.line(x, y + 8, x, y + 20, color=S.INK)
        if cathode_first:   # cathode on top: triangle points up
            S.emit(f'<polygon points="{x - 8},{y + 8} {x + 8},{y + 8} {x},{y - 8}" fill="none" '
                   f'stroke="{S.INK}" stroke-width="1.6"/>')
            S.line(x - 8, y - 8, x + 8, y - 8, color=S.INK, width=2)
            bar_marks(x, y - 8, False)
        else:
            S.emit(f'<polygon points="{x - 8},{y - 8} {x + 8},{y - 8} {x},{y + 8}" fill="none" '
                   f'stroke="{S.INK}" stroke-width="1.6"/>')
            S.line(x - 8, y + 8, x + 8, y + 8, color=S.INK, width=2)
            bar_marks(x, y + 8, False)
        S.text(x + 14, y - 2, ref, size=11, weight="bold")
        S.text(x + 14, y + 11, val, size=10, fill=S.MUTED)
        return (x, y - 20), (x, y + 20)
    S.line(x - 20, y, x - 8, y, color=S.INK)
    S.line(x + 8, y, x + 20, y, color=S.INK)
    if cathode_first:       # cathode on the left: triangle points left
        S.emit(f'<polygon points="{x + 8},{y - 8} {x + 8},{y + 8} {x - 8},{y}" fill="none" '
               f'stroke="{S.INK}" stroke-width="1.6"/>')
        S.line(x - 8, y - 8, x - 8, y + 8, color=S.INK, width=2)
        bar_marks(x - 8, y, True)
    else:
        S.emit(f'<polygon points="{x - 8},{y - 8} {x - 8},{y + 8} {x + 8},{y}" fill="none" '
               f'stroke="{S.INK}" stroke-width="1.6"/>')
        S.line(x + 8, y - 8, x + 8, y + 8, color=S.INK, width=2)
        bar_marks(x + 8, y, True)
    S.text(x, y - 13, f"{ref} {val}", size=10, anchor="middle")
    return (x - 20, y), (x + 20, y)


def series(x, y, top, bottom, gap=110):
    """Two vertical two-terminal parts in series, joined by a wire (no duplicate flags).
    top/bottom: (kind, ref, value, package, function, net_a, net_b[, fitted]); top's net_b
    must equal bottom's net_a."""
    assert top[6] == bottom[5], "series parts must share the middle net"
    _, b1 = two(top[0], x, y, *top[1:7], fitted=top[7] if len(top) > 7 else True, term_b=False)
    a2, _ = two(bottom[0], x, y + gap, *bottom[1:7], fitted=bottom[7] if len(bottom) > 7 else True,
                term_a=False)
    S.wire(b1, a2)


def crystal(x, y, ref, value, package, net_a, net_b, cap_refs, cap_value, gnd_pads=True, side="left"):
    """Crystal between net_a and net_b with a load capacitor from each side to GND."""
    D.part(ref, value, package, "Crystal")
    a, b = S.xtal(x, y, ref, value)
    D.connect(ref, "1", net_a)
    D.connect(ref, "3", net_b)
    if gnd_pads:
        D.connect(ref, "2", "GND")
        D.connect(ref, "4", "GND")
    for (px, py), net, cref in ((a, net_a, cap_refs[0]), (b, net_b, cap_refs[1])):
        ox = px - 20 if px < x else px + 20
        S.wire((px, py), (ox, py))
        S.dot(ox, py)
        D.part(cref, cap_value, "0402 C0G 50 V", "Crystal load capacitor")
        ca, cb = S.cap(ox, py + 40, cref, cap_value, label_left=px < x)
        S.wire((ox, py), ca)
        S.gnd(*cb)
        D.connect(cref, "1", net)
        D.connect(cref, "2", "GND")
        S.wire((ox, py), (ox, py - 22))
        flag(ox, py - 22, net, "left" if px < x else "right")


def decaps(x, y, net, caps, pitch=62):
    """A row of decoupling capacitors from `net` to GND. caps: list of (ref, value, package)."""
    for i, (ref, value, package) in enumerate(caps):
        cx = x + i * pitch
        two("C", cx, y, ref, value, package, f"Decoupling ({net})", net, "GND")


def connector(x, y, ref, value, package, function, pins, side="right", fitted=True, note="", w=None):
    """pins: list of (pin_number, pin_name, net). The symbol shows 'number  name'."""
    D.part(ref, value, package, function, fitted, note)
    names = [f"{num}  {name}".strip() for num, name, _ in pins]
    w = w or max(70, int(max(6.6 * len(n) for n in names)) + 20)
    h = len(pins) * S.PITCH + 12
    S.rect(x, y, w, h, fill="#f3f3f3", width=2, rx=3)
    S.text(x + w / 2, y - 22, ref, size=15, anchor="middle", weight="bold")
    S.text(x + w / 2, y - 7, value, size=11, anchor="middle", fill=S.MUTED)
    for i, ((num, name, net), label) in enumerate(zip(pins, names)):
        py = y + 18 + i * S.PITCH
        if side == "right":
            S.line(x + w, py, x + w + S.STUB, py, color=S.INK, width=1.4)
            S.text(x + w - 6, py + 4, label, size=11, anchor="end")
            end = (x + w + S.STUB, py)
        else:
            S.line(x - S.STUB, py, x, py, color=S.INK, width=1.4)
            S.text(x + 6, py + 4, label, size=11)
            end = (x - S.STUB, py)
        for n in expand_pins(num):
            D.connect(ref, n, net, name)
        flag(*end, net, side)
    if not fitted:
        dnp_mark(x + w - 28, y - 22)
    return w, h


def single(ref, value, package, function, net, x, y, side="right", pin="1", fitted=True):
    """Test point / single-pad part: a small circle with its net flag."""
    D.part(ref, value, package, function, fitted)
    D.connect(ref, pin, net)
    S.emit(f'<circle cx="{x}" cy="{y}" r="6" fill="#fff" stroke="{S.INK}" stroke-width="1.6"/>')
    S.text(x, y - 11, ref, size=10, anchor="middle", weight="bold")
    S.line(x + (6 if side == "right" else -6), y, x + (18 if side == "right" else -18), y, color=S.WIRE)
    flag(x + (18 if side == "right" else -18), y, net, side)


def mech(ref, value, package, function, x, y, net=None):
    """Mounting hole / fiducial."""
    D.part(ref, value, package, function)
    S.emit(f'<circle cx="{x}" cy="{y}" r="9" fill="#fff" stroke="{S.INK}" stroke-width="1.6"/>')
    S.emit(f'<circle cx="{x}" cy="{y}" r="4" fill="{S.INK}"/>')
    S.text(x, y - 15, ref, size=10, anchor="middle", weight="bold")
    if net:
        D.connect(ref, "1", net)
        S.line(x + 9, y, x + 22, y, color=S.WIRE)
        flag(x + 22, y, net, "right")


# ---------------------------------------------------------------------- sheet frame
def notes_box(lines, x=30, y=990, w=1080, h=180, title="NOTES"):
    S.rect(x, y, w, h, fill="#fbfbfb", stroke="#9aa4b1", width=1.2, rx=6)
    S.text(x + 12, y + 20, title, size=12, weight="bold")
    step = 15 if len(lines) <= 9 else 13
    for i, s in enumerate(lines):
        S.text(x + 12, y + 40 + i * step, s, size=10, fill=S.INK)


def table(x, y, col_w, rows, title=None, size=10, row_h=16):
    """Simple text table: rows of cells; first row bold."""
    if title:
        S.text(x, y - 8, title, size=12, weight="bold")
    total = sum(col_w)
    S.rect(x, y, total, row_h * len(rows) + 6, fill="#fff", stroke="#9aa4b1", width=1, rx=3)
    for r, row in enumerate(rows):
        cx = x + 6
        for c, cell in enumerate(row):
            S.text(cx, y + 15 + r * row_h, cell, size=size, weight="bold" if r == 0 else "normal",
                   fill=S.INK if r == 0 or c == 0 else S.MUTED)
            cx += col_w[c]
        if r == 0:
            S.line(x, y + 20, x + total, y + 20, color="#9aa4b1", width=1)
