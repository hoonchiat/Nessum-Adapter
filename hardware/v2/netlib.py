"""Netlist-aware drawing layer for the v2.0 schematic set (on top of hardware/schlib.py).

Every symbol drawn through this module is also recorded as a part with pin -> net
connections. The sheets, the BOM and the netlist therefore come from one model,
and erc() checks the model before anything is written.

Connections are made by net name (label-based schematic): each IC pin ends in a
flag naming its net, so a net connects across sheets wherever the same name
appears. Power nets get red flags or a power symbol, GND a ground symbol or a dark
flag, and "NC" a cross.

Pin numbers: connectors show real pin numbers. ICs show functional pin names only;
the numbers come from each datasheet at rev A (several datasheets are under NDA or
behind registration, see docs/v2/REVIEW.md).
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import schlib as S  # noqa: E402

POWER_NETS = {"VBUS", "VBUS_F", "+3V3", "+3V3_AX_A", "+3V3_PHY_A", "+3V3_NS_A", "NS_1V8", "NS_0V9",
              "AX_VCORE", "PHY_VDDCR", "HUB_CRFILT"}
GROUND_NETS = {"GND", "CHASSIS"}
DNP_RED = "#b3261e"


class Part:
    def __init__(self, ref, value, package, function, fitted=True, note="", sheet=""):
        self.ref, self.value, self.package, self.function = ref, value, package, function
        self.fitted, self.note, self.sheet = fitted, note, sheet
        self.pins = {}          # pin -> net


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

    def connect(self, ref, pin, net):
        p = self.parts[ref]
        if pin in p.pins and p.pins[pin] != net:
            raise ValueError(f"{ref}.{pin} connected to both {p.pins[pin]} and {net}")
        p.pins[pin] = net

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
        return errors

    def write_bom(self, path):
        """One line per group of identical parts (value, package, function, fitted)."""
        groups = {}
        for p in self.parts.values():
            key = (p.value, p.package, p.function, p.fitted, p.note)
            groups.setdefault(key, []).append(p.ref)
        rows = []
        for (value, package, function, fitted, note), refs in groups.items():
            refs.sort(key=_ref_key)
            rows.append([", ".join(refs), len(refs), value, package, function,
                         "yes" if fitted else "DNP", note])
        rows.sort(key=lambda r: _ref_key(r[0].split(",")[0]))
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["refs", "qty", "value", "package", "function", "fitted", "notes"])
            w.writerows(rows)
        print(f"wrote {path}")

    def write_netlist(self, path):
        with open(path, "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["net", "ref", "pin"])
            for net, members in sorted(self.nets().items()):
                for ref, pin in sorted(members, key=lambda m: (_ref_key(m[0]), m[1])):
                    w.writerow([net, ref, pin])
            for p in sorted(self.parts.values(), key=lambda p: _ref_key(p.ref)):
                for pin, net in sorted(p.pins.items()):
                    if net == "NC":
                        w.writerow(["NC", p.ref, pin])
        print(f"wrote {path}")


def _ref_key(ref):
    ref = ref.strip()
    head = ref.rstrip("0123456789")
    num = ref[len(head):]
    return (head, int(num) if num else 0)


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
def chip(x, y, w, ref, value, package, function, left, right, fitted=True, note="", name=None,
         bottom_note=None):
    """IC: left/right are lists of (pin, net) or None for a gap. Returns the symbol height."""
    p = D.part(ref, value, package, function, fitted, note)
    lnames = [e[0] if e else "" for e in left]
    rnames = [e[0] if e else "" for e in right]
    pins, h = S.ic(x, y, w, ref, name or value, lnames, rnames, bottom_note=bottom_note)
    for e, side in [(e, "left") for e in left] + [(e, "right") for e in right]:
        if not e:
            continue
        pin, net = e
        D.connect(ref, pin, net)
        flag(*pins[pin], net, side)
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
        D.connect(ref, num, net)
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
