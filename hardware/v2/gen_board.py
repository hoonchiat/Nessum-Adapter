#!/usr/bin/env python3
"""Generate the v2.0 board schematic set, BOMs, netlist and pin table (rev 0.8).

    python3 hardware/v2/gen_board.py

Writes hardware/v2/sheets/sheet<N>-<name>.svg (9 sheets), hardware/v2/bom-v2.csv (with
manufacturer part numbers), hardware/v2/bom-v2-purchase.csv, hardware/v2/netlist-v2.csv
and hardware/v2/pins-v2.csv from one model (netlib.py),
after an electrical-rule check (every net has at least two connections, no duplicate
designators, no part without connections, every pin of every numbered IC on its
symbol exactly once, nothing DC-connects the field side to the host GND). Exits
non-zero if the check fails.

Design: option C with the MegaChips MLKHN2601DM, with the review fixes of
docs/v2/REVIEW.md. The USB-Ethernet bridge (LAN9500Ai since rev 0.7; AX88772C before)
runs with its internal PHY, linked PHY-to-PHY to a LAN8720A RMII PHY in front of the
MLKHN2601DM, because the in-kernel drivers (smsc95xx, asix) need
a real PHY. Power comes from an external 24 V AC/DC supply through an isolated flyback
(LM5180); USB VBUS is only sensed. Pin numbers come from the datasheets listed in
DATASHEETS; the MLKHN2601DM pinout is under NDA, so its symbol stays functional.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import schlib as S  # noqa: E402
from netlib import D, chip, connector, crystal, decaps, flag, mech, notes_box, series, single, table, two  # noqa: E402

DATE = "2026-11-30"
REV = "rev 0.8"
OUT = os.path.join(HERE, "sheets")
SHEETS = [
    ("1", "overview", "Overview, block diagram, sheet index"),
    ("2", "power-input", "24 V AC/DC input, isolated 5 V"),
    ("3", "usb-3v3", "USB-C, ESD, 3.3 V buck"),
    ("4", "usb-hub-mgmt", "USB hub and management UART"),
    ("5", "usb-ethernet", "USB-Ethernet bridge (LAN9500Ai)"),
    ("6", "rmii-phy", "PHY-to-PHY link, RMII PHY, 50 MHz REF_CLK"),
    ("7", "nessum", "Nessum IC and firmware flash"),
    ("8", "line", "Line interface"),
    ("9", "test-config", "Test, programming, mechanical, configuration"),
]
N = len(SHEETS)

# Where each pin number comes from (also written to pins-v2.csv).
DATASHEETS = {
    "U1": "Microchip LAN950x DS00001875D, Table 3-9 (56-QFN)",
    "U4": "Microchip 93AA/LC/C56A/B/C DS21794G, Table 3-1 (SOIC; 'A' = x8, pin 6 NC)",
    "U5": "TI TLV62569 SLVSDG1C, Pin Functions (SOT23-5 DBV)",
    "U7": "Microchip USB2422 DS00001726B, Table 2-2",
    "U8": "Silicon Labs CP2102N data sheet rev 1.1, Table 5.2 (QFN24)",
    "U10": "Winbond W25Q32JV rev G, §3.3 (SOIC 208-mil)",
    "U12": "TI LM5180 SNVSB06D, Pin Functions (WSON-8 NGU) + Design 1 (24 V in, 5 V 1 A)",
    "U11": "Microchip LAN8720A/LAN8720Ai DS00002165B, Figure 2-1 / Tables 2-1 to 2-7",
    "D2": "USBLC6-2SC6, UMW second-source sheet (ST original pin-compatible)",
    "Y1": "ECS-2520MV series, 4-pad 2520 CMOS oscillator (1 E/D, 2 GND, 3 OUT, 4 VDD)",
    "Y2": "ECS-2520MV series, 4-pad 2520 CMOS oscillator (1 E/D, 2 GND, 3 OUT, 4 VDD)",
    "L4": "generic 4-pin SMD common-mode choke (confirm with the chosen part)",
    "D3": "generic 3-electrode SMD GDT (confirm with the chosen part)",
    "L7": "generic 4-pin SMD common-mode choke (confirm with the chosen part)",
}


# Temperature grade of every IC and specified part (rev 0.7, R-T1). The board is rated for
# −40…+70 °C ambient; with ~15 K internal rise each part must cover −40…+85 °C.
AMBIENT = (-40, 70)
REQUIRED = (-40, 85)
TEMP_GRADE = {
    "U1": (-40, 85, "LAN9500AI-ABZJ, industrial (DS00001875D note 8-5)"),
    "U2": (-40, 85, "MLKHN2601DM (Gen4-BPL brief)"),
    "U4": (-40, 85, "93LC56A-I/SN, I grade (DS21794G)"),
    "U5": (-40, 125, "TLV62569, TJ (SLVSDG1C)"),
    "U7": (-40, 85, "USB2422-I/MJ (DS00001726B)"),
    "U8": (-40, 85, "CP2102N-A02-GQFN24, grade G"),
    "U10": (-40, 85, "W25Q32JVSSIQ, I grade (rev G)"),
    "U11": (-40, 85, "LAN8720AI (DS00002165B)"),
    "U12": (-40, 150, "LM5180, TJ (SNVSB06D)"),
    "D2": (-55, 125, "USBLC6-2SC6, TJ"),
    "Y1": (-40, 85, "ECS-2520MV-…-CN, −40…+85 °C"),
    "Y2": (-40, 85, "ECS-2520MV-500-CN, −40…+85 °C"),
    "L4": (-40, 85, "specified on the BOM"),
    "L7": (-40, 85, "specified on the BOM"),
    "D3": (-40, 85, "specified on the BOM"),
}


# ---------------------------------------------------------------------------- sourcing (rev 0.8)
# Manufacturer part numbers for bom-v2.csv / bom-v2-purchase.csv. status says how far each
# number was checked (docs/v2/BOM.md):
#   ref-design  named in a vendor datasheet / reference design used for this circuit
#   verified    part number and key ratings seen in a distributor listing during the review
#   catalog     standard catalogue part (series naming); confirm stock and the reel suffix
#   verify      ordering code built from the series' code system: confirm before ordering
#   TBD         value depends on data we do not have yet (MegaChips reference design, M8)
#   PCB         copper feature, nothing to buy
REF_DESIGN, VERIFIED, CATALOG, VERIFY, TBD, PCB = "ref-design", "verified", "catalog", "verify", "TBD", "PCB"

YAGEO_0402 = {
    "5.1k 1%": "RC0402FR-075K1L", "100k 1%": "RC0402FR-07100KL", "22.1k 1%": "RC0402FR-0722K1L",
    "1k": "RC0402FR-071KL", "12.0k 1%": "RC0402FR-0712KL", "10k": "RC0402FR-0710KL", "100k": "RC0402FR-07100KL",
    "47k": "RC0402FR-0747KL", "47.5k 1%": "RC0402FR-0747K5L", "0R": "RC0402JR-070RL",
    "49.9R 1%": "RC0402FR-0749R9L", "12.1k 1%": "RC0402FR-0712K1L", "1.5k": "RC0402FR-071K5L",
    "22R": "RC0402FR-0722RL", "158k 1%": "RC0402FR-07158KL", "130k 1%": "RC0402FR-07130KL",
}

MPN_BY_VALUE = {   # (value, package) -> (manufacturer, mpn, alternate, status)
    ("100nF", "0402 X7R"): ("Murata", "GRM155R71C104KA88D", "Samsung CL05B104KO5NNNC", CATALOG),
    ("47nF", "0402 X7R"): ("Murata", "GRM155R71C473KA01D", "", CATALOG),
    ("18pF", "0402 C0G 50 V"): ("Murata", "GRM1555C1H180JA01D", "", CATALOG),
    ("22pF", "0402 C0G"): ("Murata", "GRM1555C1H220JA01D", "", CATALOG),
    ("470pF", "0402 C0G"): ("Murata", "GRM1555C1H471JA01D", "", CATALOG),
    ("1µF", "0603 X7R"): ("Murata", "GRM188R71C105KA12D", "Samsung CL10B105KO8NNNC", CATALOG),
    ("1µF", "0603 X7R, ESR ≈ 0.1 Ω"): ("Murata", "GRM188R71C105KA12D", "", CATALOG),
    ("4.7µF 10V", "0805 X7R"): ("Murata", "GRM21BR71A475KA73L", "", REF_DESIGN),      # TLV62569 DS
    ("10µF", "0805 X7R"): ("Murata", "GRM21BR71A106KE51L", "", REF_DESIGN),           # TLV62569 DS
    ("10µF 10V", "0805 X7R"): ("Murata", "GRM21BR71A106KE51L", "", REF_DESIGN),
    ("10µF 16V", "1206 X7R"): ("Murata", "GRM31CR71C106KAC7L", "", CATALOG),
    ("22µF 10V", "1206 X7R"): ("Murata", "GRM31CR71A226KE15L", "", CATALOG),
    ("100nF 100V", "1206 X7R"): ("Murata", "GRM31CR72A104KA01L", "KEMET C1206C104K1RACTU", CATALOG),
    ("4.7nF 250V", "1206 X7R"): ("KEMET", "C1206C472KARACTU", "", CATALOG),
    ("4.7µF 100V", "1210 X7S"): ("Murata", "GRM32DC72A475KE01L", "Taiyo Yuden HMK325C7475MN-TE", REF_DESIGN),  # LM5180 DS
    ("100µF 6.3V", "1210 X7S"): ("Murata", "GRM32EC70J107ME15L", "Taiyo Yuden JMK325AC7107MM-P", REF_DESIGN),  # LM5180 DS
    ("1nF Y2", "Y2 safety cap, 250 VAC"): ("Murata", "GA342QR7GF102KW01L", "", VERIFY),
    ("220µF 63V", "Al electrolytic SMD 12.5×13.5, −55…+105 °C, 0.8 A ripple"):
        ("Panasonic", "EEE-FK1J221AQ", "Panasonic EEV-FK1J221Q", VERIFIED),
    ("per DS", "0402 C0G 50 V"): ("", "", "", TBD),
    ("TBD", "0402 C0G"): ("", "", "", TBD),
    ("536k 1%", "0603"): ("Yageo", "RC0603FR-07536KL", "", CATALOG),
    ("1M", "0603"): ("Yageo", "RC0603FR-071ML", "", CATALOG),
    ("0R", "1206"): ("Yageo", "RC1206JR-070RL", "", CATALOG),
    ("0R TBD", "0402"): ("Yageo", "RC0402JR-070RL", "", TBD),
    ("120R@100M", "0603"): ("Murata", "BLM18PG121SN1D", "", CATALOG),
    ("120R@100M 0.5A", "0603"): ("Murata", "BLM18PG121SN1D", "", CATALOG),
    ("green", "0603, −40…+85 °C"): ("Würth Elektronik", "150060GS75000", "", CATALOG),
    ("yellow", "0603, −40…+85 °C"): ("Würth Elektronik", "150060YS75000", "", CATALOG),
    ("100V 1A", "SMA Schottky"): ("Diodes Inc.", "B1100-13-F", "Vishay SS1H10-E3/61T", CATALOG),
    ("SMBJ40CA", "SMB"): ("Littelfuse", "SMBJ40CA", "", CATALOG),
    ("SMCJ40CA", "SMC"): ("Littelfuse", "SMCJ40CA", "", CATALOG),
    ("100µH", "12.5×12.5 shielded, Isat 1.7 A"): ("Bourns", "SRR1260-101M", "", VERIFIED),
}

MPN_BY_REF = {
    "U1": ("Microchip", "LAN9500AI-ABZJ", "LAN9500AI-ABZJ-TR (reel)", VERIFIED),
    "U2": ("MegaChips", "MLKHN2601DM", "", CATALOG),
    "U4": ("Microchip", "93LC56A-I/SN", "93LC56AT-I/SN (reel)", CATALOG),
    "U5": ("Texas Instruments", "TLV62569DBVR", "", CATALOG),
    "U7": ("Microchip", "USB2422-I/MJ", "", CATALOG),
    "U8": ("Silicon Labs", "CP2102N-A02-GQFN24R", "", CATALOG),
    "U10": ("Winbond", "W25Q32JVSSIQ", "", CATALOG),
    "U11": ("Microchip", "LAN8720AI-CP", "LAN8720AI-CP-TR (reel)", CATALOG),
    "U12": ("Texas Instruments", "LM5180NGUR", "", REF_DESIGN),
    "D2": ("STMicroelectronics", "USBLC6-2SC6", "UMW USBLC6-2SC6", CATALOG),
    "D3": ("", "", "3-electrode SMD GDT, 90 V (e.g. Bourns 2036 series)", TBD),
    "D14": ("Diodes Inc.", "DFLZ24-7", "", REF_DESIGN),            # LM5180 Design 1
    "D15": ("Central Semiconductor", "CMDD4448 TR", "", REF_DESIGN),
    "D16": ("onsemi", "FSV340FP", "", REF_DESIGN),
    "D17": ("Nexperia", "BZX585-C5V6,115", "", REF_DESIGN),
    "D18": ("Nexperia", "PMEG4010CEH,115", "", CATALOG),
    "F2": ("Littelfuse", "1812L050/60MR", "", VERIFIED),
    "L1": ("Coilcraft", "XAL4020-222ME", "", REF_DESIGN),            # TLV62569 DS
    "L2": ("", "", "inductor per MLKHN2601DM datasheet (M8)", TBD),
    "L3": ("", "", "inductor per MLKHN2601DM datasheet (M8)", TBD),
    "L4": ("Würth Elektronik", "744227", "check against the MegaChips coupling design (R-L2)", VERIFIED),
    "L7": ("Würth Elektronik", "744227", "", VERIFIED),
    "T1": ("", "", "2–28 MHz signal transformer per MegaChips reference design (M8)", TBD),
    "T2": ("Würth Elektronik", "750317605", "Coilcraft YA8779-BL", REF_DESIGN),   # LM5180 Design 1
    "J1": ("JAE", "DX07S016JA3R1500", "Same Sky UJ20-C-H-G-SMT-3A-P16-TR", VERIFIED),
    "J2": ("Phoenix Contact", "1757242", "mating plug 1757019 (MSTB 2,5/2-ST-5,08)", CATALOG),
    "J5": ("Phoenix Contact", "1757242", "mating plug 1757019 (MSTB 2,5/2-ST-5,08)", CATALOG),
    "Y1": ("ECS", "ECS-2520MV-250-CN-TR", "", VERIFY),
    "Y2": ("ECS", "ECS-2520MV-500-CN-TR", "ECS-2520MV-500-BN-TR (±50 ppm)", VERIFIED),
    "Y3": ("", "", "31.25 MHz crystal per MLKHN2601DM datasheet (M8)", TBD),
    "Y4": ("ECS", "ECS-240-12-33Q-JES-TR", "", VERIFIED),
    "C60": ("", "", "load capacitor per Y3 crystal", TBD),
    "C61": ("", "", "load capacitor per Y3 crystal", TBD),
}
PCB_PREFIXES = ("TP", "FID", "H")
PCB_REFS = ("J3", "J4")


def mpn_for(p):
    """(manufacturer, mpn, alternate, status) for a part, or None if nothing is recorded."""
    if p.ref in MPN_BY_REF:
        return MPN_BY_REF[p.ref]
    if p.ref in PCB_REFS or (p.ref.rstrip("0123456789") in PCB_PREFIXES):
        return ("", "", "", PCB)
    if p.package == "0402" and p.value in YAGEO_0402:
        return ("Yageo", YAGEO_0402[p.value], "", CATALOG)
    return MPN_BY_VALUE.get((p.value, p.package))


def sourcing_errors():
    """Every part needs a sourcing entry (an MPN, or an explicit TBD / PCB)."""
    errors = []
    for p in D.parts.values():
        src = mpn_for(p)
        if src is None:
            errors.append(f"{p.ref} ({p.value}, {p.package}): no manufacturer part number recorded")
        elif src[3] not in (TBD, PCB) and not src[1]:
            errors.append(f"{p.ref}: status {src[3]} but no MPN")
    return errors


def temperature_errors():
    """Every numbered IC (and U2) must have a grade covering REQUIRED."""
    errors = []
    for p in D.parts.values():
        if p.pin_count is None and p.ref != "U2":
            continue
        g = TEMP_GRADE.get(p.ref)
        if g is None:
            errors.append(f"{p.ref} ({p.value}): no temperature grade recorded")
        elif g[0] > REQUIRED[0] or g[1] < REQUIRED[1]:
            errors.append(f"{p.ref} ({p.value}): rated {g[0]}…{g[1]} °C, needs {REQUIRED[0]}…{REQUIRED[1]} °C")
    return errors


def frame(num, heading, notes, draw):
    name, title = next((s[1], s[2]) for s in SHEETS if s[0] == num)
    D.sheet = num
    S.begin(f"Nessum Adapter v2.0 {REV} - sheet {num}: {title}")
    draw()
    notes_box(notes)
    S.draw_title_block(f"v2.0 {REV} — {heading}", "MegaChips MLKHN2601DM · 24 V AC/DC · −40…+70 °C · hub + LAN9500Ai + LAN8720A",
                       "v2/gen_board.py", DATE, f"{num} / {N}")
    os.makedirs(OUT, exist_ok=True)
    S.save(os.path.join(OUT, f"sheet{num}-{name}.svg"))


def ic(*args, **kw):
    """chip() with the datasheet reference filled in from DATASHEETS."""
    ref = args[3]
    return chip(*args, datasheet=DATASHEETS.get(ref, ""), **kw)


# ============================================================================ sheet 2
def sheet_power_input():
    S.section(30, 40, 1150, 360, "24 V AC/DC INPUT · FILTER · RECTIFIER  (field side: VPRI / PGND)")
    connector(70, 110, "J5", "2-pin 5.08 mm pluggable", "5.08 mm header + plug, −40…+100 °C", "24 V AC/DC supply input", [
        ("1", "24V~/= A", "PWR_IN_A"), ("2", "24V~/= B", "PWR_IN_B"),
    ])
    two("F", 380, 128, "F2", "PTC 0.5 A hold, 60 V", "1812, UL 1434, −40…+85 °C", "Input fault limit", "PWR_IN_A", "PWR_A_F",
        vertical=False)
    ic(570, 108, 110, "L7", "CM choke", "SMD common-mode choke, ≥ 1 A, −40…+85 °C", "Input common-mode choke (EMC, C-E2)",
       [("A in", "PWR_A_F", "1"), ("B in", "PWR_IN_B", "3")], [("A out", "PWR_A_C", "2"), ("B out", "PWR_B_C", "4")],
       pins=4, name="CM choke")
    two("L", 900, 128, "L5", "100µH", "12.5×12.5 shielded, Isat 1.7 A", "Input RF/EMI choke (line A)",
        "PWR_A_C", "PWR_A_L")
    two("L", 900, 200, "L6", "100µH", "12.5×12.5 shielded, Isat 1.7 A", "Input RF/EMI choke (line B)",
        "PWR_B_C", "PWR_B_L")
    two("TVS", 1080, 170, "D8", "SMCJ40CA", "SMC", "Input TVS, 40 V standoff, 1500 W, bidirectional", "PWR_A_L",
        "PWR_B_L", side_a="right", side_b="right")
    for i, (ref, a, k) in enumerate([("D10", "PWR_A_L", "VPRI"), ("D11", "PWR_B_L", "VPRI"),
                                     ("D12", "PGND", "PWR_A_L"), ("D13", "PGND", "PWR_B_L")]):
        two("SD", 110 + i * 95, 305, ref, "100V 1A", "SMA Schottky", "Input bridge rectifier", a, k)
    S.text(60, 385, "D10–D13: Schottky bridge — AC, or DC of either polarity.", size=10, fill=S.MUTED)
    two("CP", 540, 315, "C80", "220µF 63V", "Al electrolytic SMD 12.5×13.5, −55…+105 °C, 0.8 A ripple",
        "Input bulk (100 Hz ripple at 24 V AC)", "VPRI", "PGND")
    two("C", 660, 315, "C81", "4.7µF 100V", "1210 X7S", "U12 input capacitor (Design 1 CIN), at VIN/GND",
        "VPRI", "PGND")
    single("TP12", "test point", "TP 1.0 mm pad", "Test point", "VPRI", 790, 290)
    single("TP13", "test point", "TP 1.0 mm pad", "Test point", "PGND", 790, 340)
    for i, t in enumerate(["C80 keeps VPRI ≥ 12 V between 100 Hz", "peaks (2.5 W, 20.4 V rms) and rides",
                           "through ~30 ms dips at 2 W.", "D8 1500 W (surge, C-E3) clamps < 65 V",
                           "= LM5180 VIN max; C80 63 V.", "PGND ≠ host GND: no DC path (ERC)."]):
        S.text(890, 250 + i * 15, t, size=10, fill=S.MUTED)

    S.section(1200, 40, 450, 360, "SUPPLY SPECIFICATION")
    table(1215, 80, [95, 325], [
        ["Item", "Value"],
        ["Input", "24 V AC 50/60 Hz or 24 V DC, either polarity (J5)"],
        ["AC range", "20.4–26.4 V rms (−15 / +10 %) → 37.3 V peak"],
        ["DC range", "12–36 V (U12 UVLO 9.5 V on / 6.5 V off)"],
        ["Power", "~1.8 W typ. (≈ 75 mA at 24 V DC)"],
        ["Converter", "U12 LM5180 PSR flyback, +5V ±1.5 %, 1 A"],
        ["Isolation", "T2 + slot ≥ 1.5 kVrms functional (as T1)"],
        ["USB VBUS", "sensed only: hub, CP2102N, ESD"],
        ["Shared pair", "J5 may sit on the PLC pair: L5/L6 (R-L7)"],
        ["Source", "SELV only; US: NEC Class 2 (≤ 30 V rms, 100 VA)"],
        ["Ambient", "−40…+70 °C; every IC rated ≥ −40…+85 °C"],
    ], size=10, row_h=22)

    S.section(30, 420, 1620, 550, "ISOLATED FLYBACK  (U12 LM5180, TI Design 1: 24 V → 5 V 1 A, no optocoupler)  ·  "
                                  "isolation barrier at T2")
    two("R", 100, 520, "R80", "536k 1%", "0603", "U12 UVLO divider (top): 9.5 V on, 6.5 V off", "VPRI",
        "FLY_UVLO")
    two("R", 100, 650, "R81", "100k 1%", "0402", "U12 UVLO divider (bottom)", "FLY_UVLO", "PGND", side_a="right")
    two("C", 230, 650, "C82", "47nF", "0402 X7R", "U12 soft start (CSS)", "FLY_SS", "PGND", side_a="right")
    ic(420, 500, 150, "U12", "LM5180NGUR", "WSON-8 4×4 (NGU), DAP", "Isolated PSR flyback, 65 V, 1.5 A switch", [
        ("VIN", "VPRI", "3"), ("EN/UVLO", "FLY_UVLO", "4"), ("SS/BIAS", "FLY_SS", "5"), ("GND / DAP", "PGND", "8, EP"),
    ], [
        ("SW", "FLY_SW", "1"), ("FB", "FLY_FB", "2"), ("TC", "FLY_TC", "6"), ("RSET", "FLY_RSET", "7"),
    ], pins=8, ep=True, name="LM5180 (PSR flyback)")
    two("R", 760, 530, "R82", "158k 1%", "0402", "U12 RFB: SW → FB, sets 5 V with RSET", "FLY_SW", "FLY_FB",
        vertical=False)
    two("R", 760, 600, "R84", "130k 1%", "0402", "U12 RTC: diode temperature compensation", "FLY_TC", "FLY_RSET",
        vertical=False)
    two("R", 760, 720, "R83", "12.1k 1%", "0402", "U12 RSET (DS: 12.1 kΩ)", "FLY_RSET", "PGND", side_a="right")
    two("D", 930, 560, "D15", "75V 0.25A", "SOD-323 switching diode", "U12 primary clamp (DF)", "FLY_SW",
        "FLY_CLAMP")
    two("Z", 930, 690, "D14", "24V 1W", "PowerDI-123 Zener", "U12 primary clamp (DCLAMP)", "FLY_CLAMP", "VPRI",
        pins=("K", "A"), side_a="right")
    D.part("T2", "30µH 3:1 flyback", "Würth 750317605 / Coilcraft YA8779-BL, −40…+125 °C",
           "Isolated flyback transformer, ≥ 1.5 kVrms", note="pin numbers per its datasheet at rev A")
    t = S.transformer(1180, 600, "T2", "30 µH, 3:1")
    for pin, key, net, side in (("P1", "p1", "VPRI", "left"), ("P2", "p2", "FLY_SW", "left"),
                                ("S1", "s1", "FLY_SEC", "right"), ("S2", "s2", "GND", "right")):
        D.connect("T2", pin, net, pin)
        flag(*t[key], net, side)
    for (dx, dy) in ((1180 - 22, 600 - 30), (1180 + 22, 600 + 30)):
        S.emit(f'<circle cx="{dx}" cy="{dy}" r="3" fill="{S.INK}"/>')
    S.line(1180, 470, 1180, 800, color="#b3261e", width=1.6, dash="8 6")
    S.text(1180, 462, "ISOLATION ≥ 1.5 kVrms · creepage ≥ 2 mm", size=10, anchor="middle", weight="bold",
           fill="#b3261e")
    S.text(1170, 820, "field (PGND)", size=10, anchor="end", fill="#b3261e")
    S.text(1190, 820, "host (GND)", size=10, fill="#b3261e")
    two("C", 1180, 900, "C85", "1nF Y2", "Y2 safety cap, 250 VAC", "Y-capacitor across the barrier (EMC option)",
        "PGND", "GND", fitted=False, side_a="left")
    two("SD", 1400, 570, "D16", "40V 2A", "SOD-123F Schottky", "Flyback output rectifier (DFLY)", "FLY_SEC", "+5V",
        vertical=False)
    two("C", 1470, 650, "C83", "100µF 6.3V", "1210 X7S", "Flyback output (COUT)", "+5V", "GND")
    two("Z", 1580, 650, "D17", "5.6V", "SOD-523 Zener", "Output clamp / no-load limit (DOUT)", "+5V", "GND",
        pins=("K", "A"))
    single("TP11", "test point", "TP 1.0 mm pad", "Test point", "+5V", 1460, 770)
    S.text(60, 860, "Vout = (RFB / RSET) × VFB,ref − VF(D16): 158k / 12.1k per TI Design 1 → 5.0 V. RTC 130k cancels",
           size=10, fill=S.MUTED)
    S.text(60, 875, "D16's forward-voltage tempco. SS/BIAS 47 nF soft start. D14 + D15 clamp the primary ring at",
           size=10, fill=S.MUTED)
    S.text(60, 890, "VPRI + 24 V. Values from SNVSB06D Table 2 (10–65 V in, 5 V 1 A); T2 dots = flyback polarity.",
           size=10, fill=S.MUTED)
    S.text(60, 910, "T2 pins are symbolic (P1/P2/S1/S2): Würth's site refused the datasheet download; take the",
           size=10, fill=S.MUTED)
    S.text(60, 925, "numbers from the 750317605 or YA8779-BL datasheet at rev A.", size=10, fill=S.MUTED)


# ============================================================================ sheet 3
def sheet_usb_3v3():
    S.section(30, 40, 760, 930, "USB-C (DEVICE, SELF-POWERED) · ESD · VBUS SENSE · INDICATOR")
    connector(90, 110, "J1", "USB-C receptacle (USB 2.0, 16P)", "USB-C 16P SMT, −40…+85 °C", "Host connection", [
        ("A4 A9 B4 B9", "VBUS", "VBUS"),
        ("A6 B6", "D+", "USB_DP"),
        ("A7 B7", "D-", "USB_DN"),
        ("A5", "CC1", "USB_CC1"),
        ("B5", "CC2", "USB_CC2"),
        ("A8", "SBU1", "NC"),
        ("B8", "SBU2", "NC"),
        ("A1 A12 B1 B12", "GND", "GND"),
        ("S1-S4", "SHELL", "CHASSIS"),
    ])
    two("C", 470, 150, "C6", "100nF", "0402 X7R", "VBUS decoupling at J1 (VBUS is sensed only)", "VBUS", "GND")
    two("SD", 620, 140, "D18", "40V 1A", "SOD-123 Schottky", "Bench option: run the board from USB VBUS",
        "VBUS", "+5V", vertical=False, fitted=False)
    ic(470, 250, 150, "D2", "USBLC6-2SC6", "SOT-23-6", "USB ESD protection",
       [("I/O1", "USB_DP", "1, 6"), ("I/O2", "USB_DN", "3, 4")], [("VBUS", "VBUS", "5"), ("GND", "GND", "2")],
       pins=6)
    two("R", 120, 430, "R1", "5.1k 1%", "0402", "USB-C sink CC pull-down", "USB_CC1", "GND")
    two("R", 230, 430, "R2", "5.1k 1%", "0402", "USB-C sink CC pull-down", "USB_CC2", "GND")
    two("R", 400, 430, "R3", "1M", "0603", "Shield bleed to GND", "CHASSIS", "GND")
    two("C", 510, 430, "C5", "4.7nF 250V", "1206 X7R", "Shield RF bond to GND", "CHASSIS", "GND")
    S.text(60, 520, "USB 2.0 HS device behind a USB-C receptacle (sink, 5.1 kΩ on CC1/CC2).", size=10, fill=S.MUTED)
    S.text(60, 535, "Shield: R3 ∥ C5 to GND, no DC ground loop to the host. VBUS only sensed (~0.2 mA).",
           size=10, fill=S.MUTED)
    S.text(60, 550, "Route USB_DP/USB_DN as 90 Ω differential; D2 next to J1, flow-through (D+ 1→6, D- 3→4).",
           size=10, fill=S.MUTED)
    S.line(30, 600, 790, 600, color="#c9ced6", width=1, dash="4 4")
    S.text(42, 622, "POWER INDICATOR · TEST POINTS", size=12, weight="bold", fill=S.MUTED)
    series(120, 700, ("R", "R6", "1k", "0402", "Power LED resistor", "+3V3", "LED_PWR"),
           ("LED", "D5", "green", "0603, −40…+85 °C", "Power LED", "LED_PWR", "GND"), gap=80)
    single("TP1", "test point", "TP 1.0 mm pad", "Test point", "VBUS", 400, 700)
    single("TP2", "test point", "TP 1.0 mm pad", "Test point", "+3V3", 400, 760)
    single("TP3", "test point", "TP 1.0 mm pad", "Test point", "GND", 400, 820)

    S.section(820, 40, 830, 930, "+5V (isolated, sheet 2) → 3.3 V BUCK (all ICs run from +3V3)")
    ic(1080, 120, 170, "U5", "TLV62569DBV", "SOT-23-5", "Buck 5 V → 3.3 V, 2 A",
       [("VIN", "+5V", "4"), ("EN", "+5V", "1"), ("GND", "GND", "2")],
       [("SW", "BUCK_SW", "3"), ("FB", "BUCK_FB", "5")], pins=5)
    two("L", 1500, 152, "L1", "2.2µH", "4×4 mm, Isat ≥ 2 A (TLV62569 DS)", "Buck inductor", "BUCK_SW", "+3V3")
    decaps(880, 330, "+5V", [("C1", "10µF 16V", "1206 X7R"), ("C86", "100nF", "0402 X7R")], pitch=90)
    two("C", 1150, 330, "C2", "22µF 10V", "1206 X7R", "Buck output", "+3V3", "GND")
    two("C", 1240, 330, "C7", "22µF 10V", "1206 X7R", "Buck output", "+3V3", "GND")
    two("R", 1380, 330, "R4", "100k 1%", "0402", "Feedback divider (top)", "+3V3", "BUCK_FB")
    two("R", 1380, 450, "R5", "22.1k 1%", "0402", "Feedback divider (bottom)", "BUCK_FB", "GND", side_a="left")
    two("C", 1540, 330, "C8", "22pF", "0402 C0G", "Feed-forward (optional)", "+3V3", "BUCK_FB", fitted=False)
    S.text(850, 560, "Vout = 0.6 V × (1 + R4/R5) = 3.31 V. Input: +5V from the isolated flyback U12 (sheet 2).",
           size=10, fill=S.MUTED)
    S.text(850, 575, "VIN abs. max 6 V: the flyback output is clamped by D17 (5.6 V Zener, sheet 2) — R-P2 closed.",
           size=10, fill=S.MUTED)
    S.text(850, 590, "Load ≈ 0.3–0.4 A at 3.3 V (sheet 1 budget); a 2 A part leaves margin.", size=10,
           fill=S.MUTED)
    S.text(850, 605, "Layout: C1/C86 and C2/C7 tight to U5; keep the SW node small, away from USB pairs.",
           size=10, fill=S.MUTED)
    S.text(850, 620, "EN (pin 1) tied to VIN: never floating (SLVSDG1C pin table).", size=10, fill=S.MUTED)


# ============================================================================ sheet 4
def sheet_hub():
    S.section(30, 40, 1000, 930, "USB 2.0 HUB  (U7 USB2422-I: port 1 → LAN9500Ai, port 2 → CP2102N)")
    ic(330, 100, 300, "U7", "USB2422-I/MJ", "SQFN-24 4×4, EP", "2-port USB 2.0 HS hub (industrial)", [
        ("USBDP_UP", "USB_DP", "20"), ("USBDM_UP", "USB_DN", "19"), None,
        ("VBUS_DET", "HUB_VBUS_DET", "16"), ("RESET_N", "HUB_RESET_N", "15"), None,
        ("XTALIN/CLKIN", "HUB_XI", "22"), ("XTALOUT", "HUB_XO", "21"), None,
        ("RBIAS", "HUB_RBIAS", "24"), ("PLLFILT", "HUB_PLLFILT", "23"), ("CRFILT", "HUB_CRFILT", "10"), None,
        ("VDD33", "+3V3", "1, 9, 18"), ("VSS (EP only)", "GND", "EP"),
    ], [
        ("USBDP_DN1", "HUB_DN1_DP", "3"), ("USBDM_DN1", "HUB_DN1_DN", "2"),
        ("USBDP_DN2", "HUB_DN2_DP", "5"), ("USBDM_DN2", "HUB_DN2_DN", "4"), None,
        ("PRTPWR1/BC_EN1", "NC", "7"), ("PRTPWR2", "NC", "11"), ("OCS1_N", "NC", "8"), ("OCS2_N", "NC", "12"),
        None,
        ("SUSP_IND/NON_REM0", "HUB_NON_REM0", "17"), ("SMBDATA/NON_REM1", "HUB_NON_REM1", "13"),
        ("SMBCLK/CFG_SEL", "HUB_CFG_SEL", "14"), ("NC", "NC", "6"),
    ], pins=24, ep=True, bottom_note="pin numbers: USB2422 DS00001726B Table 2-2")
    crystal(170, 600, "Y4", "24MHz", "3225, ±20 ppm, CL 12 pF, −40…+125 °C", "HUB_XI", "HUB_XO", ("C10", "C11"), "18pF")
    two("R", 90, 760, "R10", "12.0k 1%", "0402", "Hub USB bias resistor (DS: 12.0 kΩ ±1 %)", "HUB_RBIAS", "GND",
        side_a="right")
    two("C", 210, 760, "C12", "1µF", "0603 X7R", "Hub core regulator filter (DS: 1.0 µF low ESR)", "HUB_CRFILT",
        "GND")
    two("C", 300, 760, "C18", "100nF", "0402 X7R", "Hub PLL regulator filter (DS: ≤ 0.1 µF)", "HUB_PLLFILT", "GND")
    two("R", 480, 640, "R11", "10k", "0402", "Hub reset pull-up (RC POR)", "+3V3", "HUB_RESET_N")
    two("C", 480, 760, "C17", "100nF", "0402 X7R", "Hub reset delay", "HUB_RESET_N", "GND", side_a="left")
    two("R", 620, 640, "R12", "100k", "0402", "VBUS_DET 2:1 divider (top, DS: 100k/100k)", "VBUS",
        "HUB_VBUS_DET")
    two("R", 620, 760, "R13", "100k", "0402", "VBUS_DET 2:1 divider (bottom)", "HUB_VBUS_DET", "GND",
        side_a="left")
    two("R", 770, 640, "R15", "47k", "0402", "Strap NON_REM1 = 1 (DS: 47–100k)", "+3V3", "HUB_NON_REM1")
    two("R", 900, 760, "R14", "47k", "0402", "Strap NON_REM0 = 0 (DS: 47–100k)", "HUB_NON_REM0", "GND",
        side_a="left")
    two("R", 770, 880, "R16", "10k", "0402", "Strap CFG_SEL = 0 (internal default config)", "HUB_CFG_SEL", "GND",
        side_a="left")
    decaps(90, 900, "+3V3", [("C13", "100nF", "0402 X7R"), ("C14", "1µF", "0603 X7R"),
                             ("C15", "100nF", "0402 X7R"), ("C16", "4.7µF 10V", "0805 X7R")], pitch=80)
    S.text(420, 930, "C13 → pin 1 (0.1 µF), C14 → pin 9 (1.0 µF, DS), C15 → pin 18", size=10, fill=S.MUTED)

    S.section(1050, 40, 600, 930, "MANAGEMENT UART  (U8 CP2102N → /dev/nessum-mgmt)")
    ic(1250, 100, 190, "U8", "CP2102N-A02-GQFN24", "QFN-24 4×4, EP", "USB-UART bridge (cp210x)", [
        ("D+", "HUB_DN2_DP", "3"), ("D-", "HUB_DN2_DN", "4"), ("VBUS", "CP_VBUS", "8"), ("RSTb", "CP_RST_N", "9"),
        None,
        ("VREGIN", "+3V3", "7"), ("VDD", "+3V3", "6"), ("VIO", "+3V3", "5"), ("GND", "GND", "2, EP"),
    ], [
        ("TXD", "CP_TXD", "21"), ("RXD", "CP_RXD", "20"), ("RTS", "NC", "19"), ("CTS", "NC", "18"),
        ("DTR", "NC", "23"), ("DSR", "NC", "22"), ("DCD", "NC", "24"), ("RI/CLK", "NC", "1"), None,
        ("GPIO.0", "NESSUM_RST_N", "14"), ("GPIO.1", "NESSUM_INT", "13"), ("GPIO.2", "NC", "12"),
        ("GPIO.3", "NC", "11"), ("SUSPEND", "NC", "17"), ("SUSPENDb", "NC", "15"), ("NC", "NC", "10, 16"),
    ], pins=24, ep=True, name="CP2102N (QFN24)")
    two("R", 1200, 600, "R22", "0R", "0402", "UART link (remove to isolate)", "CP_TXD", "NESSUM_UART_RX",
        vertical=False)
    two("R", 1200, 670, "R23", "0R", "0402", "UART link (remove to isolate)", "NESSUM_UART_TX", "CP_RXD",
        vertical=False)
    two("R", 1440, 590, "R20", "22.1k 1%", "0402", "CP2102N VBUS divider (top, DS fig. self-powered)", "VBUS",
        "CP_VBUS")
    two("R", 1440, 710, "R21", "47.5k 1%", "0402", "CP2102N VBUS divider (bottom)", "CP_VBUS", "GND",
        side_a="left")
    two("R", 1580, 590, "R24", "1k", "0402", "CP2102N RSTb pull-up (DS: 1 kΩ to VIO)", "+3V3", "CP_RST_N")
    decaps(1110, 880, "+3V3", [("C20", "4.7µF 10V", "0805 X7R"), ("C21", "100nF", "0402 X7R"),
                               ("C25", "4.7µF 10V", "0805 X7R"), ("C24", "100nF", "0402 X7R")], pitch=75)
    S.text(1420, 875, "C20/C21 → VDD + VREGIN (6, 7)", size=10, fill=S.MUTED)
    S.text(1420, 890, "C25/C24 → VIO (5)", size=10, fill=S.MUTED)
    S.text(1420, 905, "DS: 4.7 µF + 0.1 µF per power pin", size=10, fill=S.MUTED)


# ============================================================================ sheet 5
def sheet_usb_ethernet():
    S.section(30, 40, 800, 930, "USB-ETHERNET BRIDGE  (U1 LAN9500Ai, internal PHY → eth2, −40…+85 °C)")
    ic(300, 100, 260, "U1", "LAN9500AI-ABZJ", "QFN-56 8×8, EP", "USB 2.0 to 10/100 Ethernet (smsc95xx driver)", [
        ("USBDP", "HUB_DN1_DP", "12"), ("USBDM", "HUB_DN1_DN", "11"), ("VBUS_DET", "+3V3", "20"), None,
        ("nRESET", "ETH_RST_N", "24"), None,
        ("XI (25 MHz clock in)", "ETH_XI", "18"), ("XO", "NC", "19"), None,
        ("EECS", "EE_CS", "30"), ("EECLK/PWR_SEL", "EE_CLK", "29"), ("EEDO/AUTOMDIX_EN", "EE_DI", "31"),
        ("EEDI", "EE_DO", "32"), None,
        ("EXRES", "ETH_EXRES", "8"), ("USBRBIAS", "ETH_USBRBIAS", "16"), None,
        ("VDD33IO", "+3V3", "25, 35, 48, 51, 52"), ("TEST1", "+3V3", "49"),
        ("VDD33A", "+3V3_ETH_A", "4, 9, 15"), None,
        ("VDDCORE (reg. out)", "ETH_VCORE", "21, 50"), ("VDDPLL", "ETH_VPLL", "10"),
        ("VDDUSBPLL", "ETH_VUSBPLL", "17"),
    ], [
        ("TXP", "ETH_TXP", "3"), ("TXN", "ETH_TXN", "2"), ("RXP", "ETH_RXP", "6"), ("RXN", "ETH_RXN", "5"), None,
        ("nLNKA_LED/GPIO9", "ETH_LED_LINK", "27"), ("nSPD_LED/GPIO10", "NC", "28"), ("nFDX_LED/GPIO8", "NC", "26"),
        None,
        ("PHY_SEL", "GND", "34"), ("TEST2, TEST3", "GND", "13, 33"), None,
        ("TXD0–3 (straps: PU/PD)", "NC", "53-56"), ("MII TXEN…TXCLK", "NC", "41-47"),
        ("JTAG nTRST…TDI", "NC", "36-40"), ("MDC, MDIO (GPIO2/1)", "NC", "22, 23"), ("nPHY_INT", "NC", "1"),
        ("NC", "NC", "7, 14"), None,
        ("VSS (EP only)", "GND", "EP"),
    ], pins=56, ep=True, name="Microchip LAN9500Ai",
       bottom_note="pin numbers: LAN950x DS00001875D Table 3-9 (56-QFN)")
    S.text(60, 755, "Straps (DS Table 3-1/3-2/3-4, latched at POR / nRESET; internal 50 µA pulls):", size=10,
           fill=S.MUTED)
    S.text(60, 770, "PHY_SEL 34 = 0 → internal PHY (smsc95xx: phylib, PHY address 1; it fails to bind without a PHY).",
           size=10, fill=S.MUTED)
    S.text(60, 785, "PWR_SEL (EECLK 29) = 1 via R33 → self-powered without EEPROM config. EECS pull-down R34 (DS).",
           size=10, fill=S.MUTED)
    S.text(60, 800, "EEP_SIZE (53) PU = 1 → 256/512-byte x8 EEPROM. PORT_SWAP 54, RMT_WKP 55, EEP_DISABLE 56: PD = 0.",
           size=10, fill=S.MUTED)
    S.text(60, 815, "AUTOMDIX_EN (EEDO 31) PU = 1. VBUS_DET to +3V3: permanently attached to the hub (DS Table 3-4).",
           size=10, fill=S.MUTED)
    S.text(60, 830, "TEST1 → VDD33IO, TEST2/TEST3 → VSS, pins 7/14 NC (DS). MII, JTAG, MDIO pins unused in internal-PHY",
           size=10, fill=S.MUTED)
    S.text(60, 845, "mode (internal pulls). The driver enables the LED function of pins 26–28.", size=10, fill=S.MUTED)

    S.section(850, 40, 800, 260, "CONFIGURATION EEPROM  (U4 93LC56A, x8, 256 bytes)")
    ic(1010, 110, 130, "U4", "93LC56A", "SOIC-8", "LAN9500Ai configuration EEPROM (x8)",
       [("CS", "EE_CS", "1"), ("CLK", "EE_CLK", "2"), ("DI", "EE_DI", "3"), ("DO", "EE_DO", "4")],
       [("VCC", "+3V3", "8"), ("NC", "NC", "6"), ("NC", "NC", "7"), ("VSS", "GND", "5")],
       pins=8, name="93LC56A-I/SN (pin 6 NC on 'A')")
    two("C", 1330, 150, "C32", "100nF", "0402 X7R", "Decoupling (+3V3, U4)", "+3V3", "GND")
    two("R", 1440, 150, "R33", "10k", "0402", "Strap PWR_SEL = 1 (self-powered) on EECLK", "+3V3", "EE_CLK")
    two("R", 1560, 215, "R34", "10k", "0402", "EECS pull-down (DS: prevents false select at power-up)", "EE_CS",
        "GND", side_a="left")
    S.text(870, 255, "x8 required (DS §5.7: 128 × 8 or 256/512 × 8). Map (Table 5-57): 00h = A5h signature,",
           size=10, fill=S.MUTED)
    S.text(870, 270, "01h–06h MAC, 09h config flags. The factory writes only 01h–06h (sheet 9).", size=10,
           fill=S.MUTED)

    S.section(850, 320, 800, 290, "CLOCK · BIAS · RESET · LINK LED")
    ic(930, 395, 110, "Y1", "25MHz osc", "2520 oscillator, 3.3 V, ±25 ppm, −40…+85 °C", "LAN9500Ai clock",
       [("OE/ST", "+3V3", "1"), ("VDD", "+3V3", "4")], [("OUT", "ETH_CLK25", "3"), ("GND", "GND", "2")],
       pins=4, name="25 MHz CMOS osc")
    two("C", 1170, 420, "C30", "100nF", "0402 X7R", "Decoupling (+3V3, Y1)", "+3V3", "GND")
    two("R", 1000, 520, "R35", "22R", "0402", "Y1 clock series (EMI)", "ETH_CLK25", "ETH_XI", vertical=False)
    S.text(870, 585, "DS §8.7: XI takes a 0–3.3 V 25 MHz clock (±50 ppm), XO open.", size=10, fill=S.MUTED)
    two("R", 1280, 420, "R30", "12.0k 1%", "0402", "LAN9500Ai PHY bias EXRES (DS: 12.0 kΩ ±1 % for 'A')",
        "ETH_EXRES", "GND", side_a="right")
    two("R", 1400, 420, "R32", "12.0k 1%", "0402", "LAN9500Ai USB bias USBRBIAS (DS: 12 kΩ ±1 %)", "ETH_USBRBIAS",
        "GND", side_a="right")
    two("C", 1190, 540, "C78", "100nF", "0402 X7R", "LAN9500Ai reset delay (option)", "ETH_RST_N", "GND",
        side_a="right", fitted=False)
    single("TP10", "test point", "TP 1.0 mm pad", "Test point", "ETH_RST_N", 1330, 530)
    series(1540, 390, ("R", "R31", "1k", "0402", "LAN9500Ai link LED resistor", "+3V3", "ETH_LED_A"),
           ("LED", "D6", "green", "0603, −40…+85 °C", "Link/activity LED (on-board PHY link)", "ETH_LED_A",
            "ETH_LED_LINK"), gap=90)

    S.section(850, 630, 800, 340, "SUPPLIES  (DS §4 Figure 4-1: internal core regulator → VDDCORE)")
    two("FB", 985, 690, "FB2", "120R@100M 0.5A", "0603", "LAN9500Ai analog 3.3 V filter (VDD33A)", "+3V3",
        "+3V3_ETH_A")
    two("FB", 985, 760, "FB5", "120R@100M 0.5A", "0603", "VDDCORE → VDDPLL filter (DS Fig. 4-1)", "ETH_VCORE",
        "ETH_VPLL")
    two("FB", 985, 830, "FB6", "120R@100M 0.5A", "0603", "VDDCORE → VDDUSBPLL filter (DS Fig. 4-1)", "ETH_VCORE",
        "ETH_VUSBPLL")
    decaps(1130, 700, "+3V3", [("C39", "10µF", "0805 X7R"), ("C35", "100nF", "0402 X7R"),
                               ("C36", "100nF", "0402 X7R"), ("C37", "100nF", "0402 X7R"),
                               ("C38", "100nF", "0402 X7R"), ("C34", "100nF", "0402 X7R")], pitch=62)
    decaps(1130, 820, "+3V3_ETH_A", [("C41", "1µF", "0603 X7R"), ("C40", "100nF", "0402 X7R"),
                                     ("C46", "100nF", "0402 X7R"), ("C47", "100nF", "0402 X7R")], pitch=95)
    decaps(1130, 920, "ETH_VCORE", [("C33", "1µF", "0603 X7R, ESR ≈ 0.1 Ω"), ("C58", "100nF", "0402 X7R"),
                                    ("C59", "100nF", "0402 X7R")], pitch=90)
    decaps(1430, 920, "ETH_VPLL", [("C75", "100nF", "0402 X7R")], pitch=90)
    decaps(1560, 920, "ETH_VUSBPLL", [("C76", "100nF", "0402 X7R")], pitch=90)
    S.text(1500, 690, "C35–C38, C34 → VDD33IO", size=10, fill=S.MUTED)
    S.text(1500, 705, "25/35/48/51/52; C39 bulk.", size=10, fill=S.MUTED)
    S.text(1500, 810, "C40/C46/C47 → VDD33A", size=10, fill=S.MUTED)
    S.text(1500, 825, "4/9/15; C41 bulk.", size=10, fill=S.MUTED)


# ============================================================================ sheet 6
def sheet_rmii_phy():
    S.section(30, 40, 700, 600, "PHY-TO-PHY LINK  (U1 internal PHY ↔ U11, on-board, no magnetics)")
    for i, (ref, a, b) in enumerate([("C42", "ETH_TXP", "PHY_RXP"), ("C43", "ETH_TXN", "PHY_RXN"),
                                     ("C44", "ETH_RXP", "PHY_TXP"), ("C45", "ETH_RXN", "PHY_TXN")]):
        two("C", 380, 120 + i * 70, ref, "100nF", "0402 X7R", "PHY-to-PHY AC coupling", a, b, vertical=False)
    for i, (ref, net) in enumerate([("R40", "ETH_TXP"), ("R41", "ETH_TXN"), ("R42", "ETH_RXP"), ("R43", "ETH_RXN"),
                                    ("R44", "PHY_TXP"), ("R45", "PHY_TXN"), ("R46", "PHY_RXP"),
                                    ("R47", "PHY_RXN")]):
        x = 110 + (i % 4) * 150
        y = 440 if i < 4 else 560
        two("R", x, y, ref, "49.9R 1%", "0402", "Line bias (current-mode PHY)", "+3V3", net, side_b="right")
    S.text(50, 625, "Crossed pairs: TX→RX both ways. Bias per both PHY app notes; validate on eval (R-E3).",
           size=10, fill=S.MUTED)

    S.section(30, 660, 700, 310, "50 MHz RMII REF_CLK  (Y2 → U11 CLKIN and U2 REF_CLK, star)")
    ic(150, 740, 130, "Y2", "50MHz osc", "2520 oscillator, 3.3 V, ±25 ppm, −40…+85 °C", "RMII REF_CLK source",
       [("OE/ST", "+3V3", "1"), ("VDD", "+3V3", "4")], [("OUT", "OSC50_OUT", "3"), ("GND", "GND", "2")],
       pins=4, name="50 MHz CMOS osc")
    two("C", 110, 880, "C57", "100nF", "0402 X7R", "Decoupling (+3V3, Y2)", "+3V3", "GND")
    two("R", 520, 750, "R56", "22R", "0402", "REF_CLK series to U2 (sheet 7)", "OSC50_OUT", "RMII_REF_CLK",
        vertical=False)
    two("R", 520, 830, "R55", "22R", "0402", "REF_CLK series to U11 CLKIN", "OSC50_OUT", "PHY_CLKIN",
        vertical=False)
    S.text(300, 900, "REF_CLK In mode (LAN8720A §3.7.4.1, nINTSEL = 1).", size=10, fill=S.MUTED)
    S.text(300, 915, "Equal-length branches; R55/R56 at Y2.", size=10, fill=S.MUTED)
    S.text(300, 930, "REF_CLK Out mode is NOT RMII-compliant (R-E6).", size=10, fill=S.MUTED)

    S.section(750, 40, 900, 930, "RMII PHY  (U11 LAN8720AI, REF_CLK In mode)")
    ic(1080, 100, 220, "U11", "LAN8720AI-CP", "QFN-24 4×4, EP", "10/100 RMII Ethernet PHY", [
        ("TXP", "PHY_TXP", "21"), ("TXN", "PHY_TXN", "20"), ("RXP", "PHY_RXP", "23"), ("RXN", "PHY_RXN", "22"), None,
        ("XTAL1/CLKIN", "PHY_CLKIN", "5"), ("XTAL2", "NC", "4"), ("RBIAS", "PHY_RBIAS", "24"), None,
        ("VDD1A", "+3V3_PHY_A", "19"), ("VDD2A", "+3V3_PHY_A", "1"), ("VDDCR", "PHY_VDDCR", "6"),
        ("VDDIO", "+3V3", "9"), ("VSS (EP)", "GND", "EP"),
    ], [
        ("RXD0/MODE0", "RMII_RXD0", "8"), ("RXD1/MODE1", "RMII_RXD1", "7"), ("CRS_DV/MODE2", "RMII_CRS_DV", "11"),
        ("RXER/PHYAD0", "PHY_RXER", "10"), ("TXEN", "RMII_TX_EN", "16"), ("TXD0", "RMII_TXD0", "17"),
        ("TXD1", "RMII_TXD1", "18"), ("nINT/REFCLKO", "NC", "14"), ("MDIO", "RMII_MDIO", "12"),
        ("MDC", "RMII_MDC", "13"), ("nRST", "PHY_RST_N", "15"), ("LED1/REGOFF", "PHY_REGOFF", "3"),
        ("LED2/nINTSEL", "PHY_NINTSEL", "2"),
    ], pins=24, ep=True, name="LAN8720AI", bottom_note="pin numbers: LAN8720A DS00002165B")
    two("R", 860, 520, "R48", "12.1k 1%", "0402", "PHY bias resistor (DS: 12.1 kΩ ±1 %)", "PHY_RBIAS", "GND",
        side_a="right")
    two("R", 1450, 520, "R51", "0R", "0402", "PHY reset from Nessum GPIO (option)", "NESSUM_PHY_RST_N",
        "PHY_RST_N", vertical=False, fitted=False)
    two("C", 820, 680, "C50", "1µF", "0603 X7R", "PHY core regulator output", "PHY_VDDCR", "GND")
    two("C", 920, 680, "C51", "470pF", "0402 C0G", "PHY core regulator output", "PHY_VDDCR", "GND")
    two("R", 1050, 680, "R49", "1.5k", "0402", "MDIO pull-up", "+3V3", "RMII_MDIO")
    two("R", 1180, 680, "R50", "10k", "0402", "PHY reset pull-up (RC POR)", "+3V3", "PHY_RST_N")
    two("C", 1310, 680, "C56", "100nF", "0402 X7R", "PHY reset delay", "PHY_RST_N", "GND", side_a="left")
    two("C", 1430, 680, "C55", "100nF", "0402 X7R", "Decoupling (+3V3, U11 VDDIO)", "+3V3", "GND")
    two("R", 860, 800, "R52", "10k", "0402", "Strap REGOFF = 0 (internal 1.2 V on)", "PHY_REGOFF", "GND",
        side_a="right")
    two("R", 1010, 800, "R53", "10k", "0402", "Strap nINTSEL = 1 (REF_CLK In mode)", "+3V3", "PHY_NINTSEL")
    two("R", 1160, 800, "R54", "10k", "0402", "Strap PHYAD0 = 0 (internal pull-down)", "PHY_RXER", "GND",
        side_a="right", fitted=False)
    two("FB", 860, 925, "FB3", "120R@100M", "0603", "PHY analog supply filter", "+3V3", "+3V3_PHY_A")
    decaps(1040, 910, "+3V3_PHY_A", [("C52", "100nF", "0402 X7R"), ("C53", "100nF", "0402 X7R"),
                                     ("C54", "4.7µF 10V", "0805 X7R")], pitch=100)
    S.text(1330, 860, "XTAL2 (4) NC with an external", size=10, fill=S.MUTED)
    S.text(1330, 875, "clock (DS pin table).", size=10, fill=S.MUTED)
    S.text(1330, 890, "nINT (14) open-drain, unused.", size=10, fill=S.MUTED)
    S.text(1330, 905, "MODE[2:0] = 111, PHYAD0 = 0:", size=10, fill=S.MUTED)
    S.text(1330, 920, "internal pulls.", size=10, fill=S.MUTED)


# ============================================================================ sheet 7
def sheet_nessum():
    S.section(30, 40, 1620, 930, "NESSUM IC  (U2 MLKHN2601DM: Gen4-BPL, Multihop, 800 Ω RX)  ·  FIRMWARE FLASH U10")
    ic(560, 100, 300, "U2", "MLKHN2601DM", "QFN-64, EP", "Nessum (HD-PLC4) communication IC", [
        ("REF_CLK", "RMII_REF_CLK"), ("CRS_DV", "RMII_CRS_DV"), ("RXD0", "RMII_RXD0"), ("RXD1", "RMII_RXD1"),
        ("TX_EN", "RMII_TX_EN"), ("TXD0", "RMII_TXD0"), ("TXD1", "RMII_TXD1"), ("MDC", "RMII_MDC"),
        ("MDIO", "RMII_MDIO"), None,
        ("UART0_TXD", "NESSUM_UART_TX"), ("UART0_RXD", "NESSUM_UART_RX"),
        ("UART1_TXD", "NESSUM_DBG_TX"), ("UART1_RXD", "NESSUM_DBG_RX"), None,
        ("RESET_N", "NESSUM_RST_N"), ("GPIO (INT)", "NESSUM_INT"), ("GPIO (PHY RST)", "NESSUM_PHY_RST_N"),
        ("GPIO (LED)", "NESSUM_LED"), ("BOOT straps", "NS_BOOT"), None,
        ("TCK", "NS_TCK"), ("TMS", "NS_TMS"), ("TDI", "NS_TDI"), ("TDO", "NS_TDO"),
    ], [
        ("AFE_TXP", "AFE_TXP"), ("AFE_TXN", "AFE_TXN"), ("AFE_RXP", "AFE_RXP"), ("AFE_RXN", "AFE_RXN"), None,
        ("SF_CS_N", "FL_CS_N"), ("SF_CLK", "FL_SCK_U"), ("SF_DI (IO0)", "FL_MOSI"), ("SF_DO (IO1)", "FL_MISO"),
        None,
        ("XTAL_IN", "NS_XI"), ("XTAL_OUT", "NS_XO"), None,
        ("DCDC1_SW", "NS_SW1"), ("VDD18 (in/sense)", "NS_1V8"), ("DCDC2_SW", "NS_SW2"),
        ("VDD09 (in/sense)", "NS_0V9"), None,
        ("VDD33 (all)", "+3V3"), ("AVDD33", "+3V3_NS_A"), ("GND / EP", "GND"),
    ], name="MegaChips MLKHN2601DM",
       bottom_note="FUNCTIONAL symbol, no pin numbers: no public pinout (datasheet under NDA, M8)")
    # left column: reset, interrupt, boot straps, LED
    two("R", 110, 170, "R60", "10k", "0402", "Nessum reset pull-up", "+3V3", "NESSUM_RST_N")
    two("C", 110, 290, "C62", "100nF", "0402 X7R", "Nessum reset delay", "NESSUM_RST_N", "GND", side_a="right")
    two("R", 260, 170, "R68", "10k", "0402", "NESSUM_INT pull-up", "+3V3", "NESSUM_INT")
    two("R", 110, 430, "R65", "10k", "0402", "Boot strap pull-down (per DS)", "NS_BOOT", "GND", fitted=False)
    two("R", 260, 430, "R66", "10k", "0402", "Boot strap pull-up (per DS)", "+3V3", "NS_BOOT", fitted=False)
    series(110, 600, ("R", "R67", "1k", "0402", "PLC link LED resistor", "NESSUM_LED", "LED_NS_A", False),
           ("LED", "D7", "yellow", "0603, −40…+85 °C", "PLC link LED (firmware TBD)", "LED_NS_A", "GND", False), gap=80)
    S.text(60, 740, "R65/R66: boot-mode straps, values per", size=10, fill=S.MUTED)
    S.text(60, 754, "datasheet (unknown). D7/R67: fit once", size=10, fill=S.MUTED)
    S.text(60, 768, "the firmware drives a link-LED GPIO.", size=10, fill=S.MUTED)
    S.text(60, 790, "UART1 + JTAG go to the debug pads J4", size=10, fill=S.MUTED)
    S.text(60, 804, "(sheet 9, DNP).", size=10, fill=S.MUTED)

    # right: clock, DC-DC, supplies, flash
    crystal(1110, 130, "Y3", "31.25MHz", "3225, ±50 ppm total, −40…+85 °C, CL per DS", "NS_XI", "NS_XO", ("C60", "C61"), "per DS")
    two("L", 1150, 300, "L2", "2.2µH TBD", "2016, per DS", "Nessum DC-DC 1.8 V inductor", "NS_SW1", "NS_1V8")
    two("L", 1150, 380, "L3", "2.2µH TBD", "2016, per DS", "Nessum DC-DC 0.9 V inductor", "NS_SW2", "NS_0V9")
    decaps(1330, 300, "NS_1V8", [("C63", "10µF 10V", "0805 X7R"), ("C65", "100nF", "0402 X7R")], pitch=80)
    decaps(1500, 300, "NS_0V9", [("C64", "10µF 10V", "0805 X7R"), ("C66", "100nF", "0402 X7R")], pitch=80)
    decaps(1060, 500, "+3V3", [("C67", "100nF", "0402 X7R"), ("C68", "100nF", "0402 X7R"),
                               ("C69", "100nF", "0402 X7R"), ("C71", "100nF", "0402 X7R"),
                               ("C70", "10µF 10V", "0805 X7R")], pitch=60)
    two("FB", 1420, 470, "FB4", "120R@100M", "0603", "Nessum analog supply filter", "+3V3", "+3V3_NS_A")
    decaps(1430, 560, "+3V3_NS_A", [("C72", "100nF", "0402 X7R"), ("C73", "4.7µF 10V", "0805 X7R")], pitch=100)
    S.text(1040, 440, "DC-DC parts (L2/L3, C63–C66) per datasheet; values are placeholders.", size=10,
           fill=S.MUTED)

    ic(1180, 700, 170, "U10", "W25Q32JVSSIQ", "SOIC-8 208 mil", "SPI NOR flash 32 Mbit (Nessum firmware)",
       [("/CS", "FL_CS_N", "1"), ("CLK", "FL_SCK", "6"), ("DI (IO0)", "FL_MOSI", "5"), ("DO (IO1)", "FL_MISO", "2")],
       [("VCC", "+3V3", "8"), ("/WP (IO2)", "FL_WP_N", "3"), ("/HOLD (IO3)", "FL_HOLD_N", "7"), ("GND", "GND", "4")],
       pins=8, name="W25Q32JV (2–4 MB class)")
    two("R", 1000, 860, "R64", "22R", "0402", "Flash clock series (EMI)", "FL_SCK_U", "FL_SCK", vertical=False)
    two("R", 1450, 870, "R61", "10k", "0402", "Flash /WP pull-up", "+3V3", "FL_WP_N")
    two("R", 1560, 870, "R62", "10k", "0402", "Flash /HOLD pull-up", "+3V3", "FL_HOLD_N")
    two("R", 1150, 900, "R63", "10k", "0402", "Flash /CS pull-up (deselected in reset)", "+3V3", "FL_CS_N",
        side_b="left")
    two("C", 1280, 900, "C74", "100nF", "0402 X7R", "Decoupling (+3V3, U10)", "+3V3", "GND")


# ============================================================================ sheet 8
def sheet_line():
    S.section(30, 40, 1620, 930, "LINE INTERFACE  (AFE → coupling → T1 → DC block → protection → J2)")
    for i, (ref, a, b) in enumerate([("R90", "AFE_TXP", "LINE_P_INT"), ("R92", "AFE_RXP", "LINE_P_INT"),
                                     ("R91", "AFE_TXN", "LINE_N_INT"), ("R93", "AFE_RXN", "LINE_N_INT")]):
        two("R", 220, 200 + i * 90, ref, "0R TBD", "0402", "AFE combining network (per reference design)",
            a, b, vertical=False)
    two("C", 520, 245, "C90", "TBD", "0402 C0G", "AFE coupling (per reference design)", "LINE_P_INT",
        "XFMR_P1", vertical=False)
    two("C", 520, 425, "C91", "TBD", "0402 C0G", "AFE coupling (per reference design)", "LINE_N_INT",
        "XFMR_P2", vertical=False)
    S.text(120, 560, "Placeholder topology: TX and RX pins combined onto one winding through R90–R93 and",
           size=10, fill=S.MUTED)
    S.text(120, 575, "C90/C91. The brief says the line driver and the 800 Ω RX termination are ON-CHIP;",
           size=10, fill=S.MUTED)
    S.text(120, 590, "replace with the MegaChips reference design (M8).", size=10, fill=S.MUTED)

    D.part("T1", "wideband 1:1 TBD", "SMD signal transformer, −40…+85 °C or wider", "Line coupling transformer, ≥1.5 kVrms")
    t = S.transformer(800, 335, "T1", "2–28 MHz, ratio per ref. design")
    for pin, key, net, side in (("1", "p1", "XFMR_P1", "left"), ("2", "p2", "XFMR_P2", "left"),
                                ("3", "s1", "XFMR_S1", "right"), ("4", "s2", "XFMR_S2", "right")):
        D.connect("T1", pin, net)
        flag(*t[key], net, side)
    S.line(800, 200, 800, 520, color="#b3261e", width=1.6, dash="8 6")
    S.text(800, 190, "FUNCTIONAL ISOLATION ≥ 1.5 kVrms · creepage ≥ 2 mm", size=10, anchor="middle",
           weight="bold", fill="#b3261e")
    S.text(790, 540, "host / USB ground", size=10, anchor="end", fill="#b3261e")
    S.text(810, 540, "field wiring", size=10, fill="#b3261e")

    two("C", 1030, 305, "C3", "100nF 100V", "1206 X7R", "DC block (24 V DC / 50–60 Hz AC)", "XFMR_S1", "LINE_A_C",
        vertical=False)
    two("C", 1030, 365, "C4", "100nF 100V", "1206 X7R", "DC block (24 V DC / 50–60 Hz AC)", "XFMR_S2", "LINE_B_C",
        vertical=False)
    ic(1180, 560, 120, "L4", "CM choke", "SMD common-mode choke, low DM leakage 2–28 MHz, −40…+85 °C",
       "Line common-mode choke (CE line-port emissions, C-E1)",
       [("A in", "LINE_A_C", "1"), ("B in", "LINE_B_C", "3")], [("A out", "LINE_A", "2"), ("B out", "LINE_B", "4")],
       pins=4, name="CM choke")
    two("R", 1260, 305, "R94", "0R", "1206", "Bypass of L4 (line A), if L4 not needed", "LINE_A_C", "LINE_A",
        vertical=False, fitted=False)
    two("R", 1260, 365, "R95", "0R", "1206", "Bypass of L4 (line B), if L4 not needed", "LINE_B_C", "LINE_B",
        vertical=False, fitted=False)
    two("TVS", 1420, 450, "D1", "SMBJ40CA", "SMB", "Line TVS, 40 V standoff, bidirectional", "LINE_A",
        "LINE_B", side_a="right", side_b="right")
    ic(1180, 720, 110, "D3", "GDT 3-electrode", "3-electrode GDT, 90 V, −40…+85 °C", "Line surge to chassis (outdoor runs)",
       [("A", "LINE_A", "1"), ("B", "LINE_B", "3")], [("G", "CHASSIS", "2")], pins=3, fitted=False,
       name="GDT 90 V")
    connector(1530, 160, "J2", "2-pin 5.08 mm pluggable", "5.08 mm header + plug, −40…+100 °C", "Field line connector",
              [("1", "LINE_A", "LINE_A"), ("2", "LINE_B", "LINE_B")], side="left")
    S.text(900, 860, "Medium: existing RS-485 twisted pair (daisy chain → 800 Ω RX variant) OR 24 V AC/DC cable.",
           size=10, fill=S.MUTED)
    S.text(900, 875, "No RS-485 transceivers may stay on the pair. 24 V loads need RF chokes (v1 spec §6.2).",
           size=10, fill=S.MUTED)
    S.text(900, 890, "D1 sits on the field side and sees the line voltage: 24 V AC +10 % peaks at 37.3 V.",
           size=10, fill=S.MUTED)


# ============================================================================ sheet 9
def sheet_test():
    S.section(30, 40, 560, 500, "PROGRAMMING / DEBUG PADS · TEST POINTS")
    connector(120, 100, "J3", "SPI flash programming pads", "7 × 1.0 mm pogo pads", "In-circuit U10 programming", [
        ("1", "+3V3", "+3V3"), ("2", "GND", "GND"), ("3", "CS#", "FL_CS_N"), ("4", "CLK", "FL_SCK"),
        ("5", "MOSI", "FL_MOSI"), ("6", "MISO", "FL_MISO"), ("7", "RESET#", "NESSUM_RST_N"),
    ], side="right")
    connector(120, 320, "J4", "Nessum debug pads", "8 × 1.0 mm pads", "UART1 + JTAG (engineering only)", [
        ("1", "GND", "GND"), ("2", "DBG_TX", "NESSUM_DBG_TX"), ("3", "DBG_RX", "NESSUM_DBG_RX"),
        ("4", "TCK", "NS_TCK"), ("5", "TMS", "NS_TMS"), ("6", "TDI", "NS_TDI"), ("7", "TDO", "NS_TDO"),
        ("8", "+3V3", "+3V3"),
    ], side="right", fitted=False)
    for i, (ref, net) in enumerate([("TP4", "RMII_REF_CLK"), ("TP5", "NESSUM_UART_TX"), ("TP6", "NESSUM_UART_RX"),
                                    ("TP7", "NESSUM_RST_N"), ("TP8", "NS_1V8"), ("TP9", "NS_0V9")]):
        single(ref, "test point", "TP 1.0 mm pad", "Test point", net, 380, 110 + i * 60)
    S.text(330, 500, "J3: hold NESSUM_RST_N low (pin 7)", size=10, fill=S.MUTED)
    S.text(330, 514, "while programming U10 in circuit.", size=10, fill=S.MUTED)

    S.section(30, 560, 560, 410, "MECHANICAL")
    mech("H1", "M2.5 plated", "MH 2.7 mm plated", "Mounting hole (chassis bond)", 90, 630, "CHASSIS")
    mech("H2", "M2.5 plated", "MH 2.7 mm plated", "Mounting hole (chassis bond)", 90, 690, "CHASSIS")
    mech("H3", "M2.5 NPTH", "MH 2.7 mm NPTH", "Mounting hole", 330, 630)
    mech("H4", "M2.5 NPTH", "MH 2.7 mm NPTH", "Mounting hole", 330, 690)
    for i, ref in enumerate(["FID1", "FID2", "FID3"]):
        mech(ref, "fiducial", "1 mm Cu, 2 mm mask", "Assembly fiducial", 90 + i * 120, 780)
    S.text(50, 830, "4-layer: signal / GND / +3V3 / signal. 90 Ω USB pairs, 100 Ω PHY-to-PHY pairs,", size=10,
           fill=S.MUTED)
    S.text(50, 845, "50 Ω single-ended RMII (< 50 mm). Isolation slots under T1 and T2 free of copper;",
           size=10, fill=S.MUTED)
    S.text(50, 860, "field copper (VPRI/PGND, J5; LINE_*, J2) ≥ 2 mm from host copper (GND side).",
           size=10, fill=S.MUTED)

    S.section(610, 40, 1040, 930, "CONFIGURATION THE BOARD NEEDS (factory station / straps)")
    table(630, 90, [190, 200, 630], [
        ["Device", "Setting", "Value / why (datasheet reference)"],
        ["U4 LAN9500Ai EEPROM", "MAC address", "bytes 01h–06h, first octet at 01h (DS Table 5-57); smsc95xx reads 01h"],
        ["", "Signature 00h", "left blank (≠ A5h): no autoload, HW defaults + straps apply (DS §5.7.3)"],
        ["", "Driver", "smsc95xx reads 01h–06h at bind, writes ADDRL/H; invalid → random MAC"],
        ["", "Power / RWU", "self-powered by PWR_SEL strap (R33); no remote wakeup (RMT_WKP = 0)"],
        ["", "Custom strings", "optional: full image with A5h + descriptors per Table 5-57"],
        ["", "PHY mode", "internal PHY: PHY_SEL pin 34 = 0, NOT an external MII PHY (R-E1)"],
        ["U8 CP2102N", "Power mode", "self-powered (board runs from 24 V, R-U1)"],
        ["", "GPIO.0 / GPIO.1", "push-pull, reset state high (NESSUM_RST_N) / input (INT)"],
        ["", "Serial / strings", "factory-unique serial identifies the unit; strings optional"],
        ["U7 USB2422", "NON_REM[1:0]", "10 (R15 47k up on pin 13, R14 47k down on pin 17): ports 1+2 fixed"],
        ["", "CFG_SEL", "0 (R16 10k down on pin 14): internal default, self-powered — correct (R-U1)"],
        ["U11 LAN8720AI", "nINTSEL / REGOFF", "1 / 0 (R53 up / R52 down): REF_CLK In from Y2, 1.2 V reg. on (R-E6)"],
        ["", "PHYAD / MODE", "0 / 111 (internal pulls): address 0, auto-negotiation all modes"],
        ["U2 MLKHN2601DM", "Firmware", "MegaChips image in U10 (J3 or pre-programmed)"],
        ["", "Network key", "programmed + locked by the factory station — storage TBD (M1/M2)"],
        ["", "Boot straps", "per datasheet (R65/R66, TBD)"],
    ], title="Configuration checklist", size=10, row_h=18)
    table(630, 470, [260, 760], [
        ["Rail", "Consumers"],
        ["24 V AC/DC → VPRI (field)", "J5 → F2 → L5/L6 → D10–D13 → C80: U12 LM5180 only (isolated by T2)"],
        ["+5V (U12, isolated)", "U5 buck (and D18 bench option from VBUS, DNP)"],
        ["VBUS (sense only)", "D2, hub VBUS_DET divider, CP2102N VBUS divider (~0.1 mA)"],
        ["+3V3 (U5, 2 A)", "U1, U2, U4, U7, U8, U10, U11, Y2, LEDs"],
        ["+3V3_ETH_A / _PHY_A / _NS_A", "analog supplies of U1 / U11 / U2 via FB2 / FB3 / FB4"],
        ["ETH_VCORE (U1 regulator)", "U1 VDDCORE; → FB5 → VDDPLL, → FB6 → VDDUSBPLL (DS Fig. 4-1)"],
        ["PHY_VDDCR, HUB_CRFILT/PLLFILT", "on-chip regulators of U11 / U7 (output capacitors only)"],
        ["NS_1V8, NS_0V9", "MLKHN2601DM on-chip DC-DC outputs (L2/L3)"],
    ], title="Power rails", size=10, row_h=18)
    rows = [["Ref", "Pin numbers from", "Rated (needs −40…+85 °C)"]]
    rows += [[r, d, "{}…+{} °C".format(*TEMP_GRADE[r][:2]) if r in TEMP_GRADE else "—"] for r, d in DATASHEETS.items()]
    rows.append(["U2", "none: MLKHN2601DM pinout under NDA (functional symbol)", "-40…+85 °C"])
    rows.append(["T2", "symbolic P1/P2/S1/S2: Würth 750317605 sheet not downloadable", "-40…+125 °C"])
    table(630, 680, [55, 745, 220], rows, title="Datasheets behind the pin numbers (pins-v2.csv) and temperature grades",
          size=10, row_h=17)


# ============================================================================ sheet 1
def arrow(x1, y1, x2, y2, label=None, color=S.WIRE):
    S.line(x1, y1, x2, y2, color=color, width=2)
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    for da in (2.6, -2.6):
        S.line(x2, y2, x2 + 10 * math.cos(a + da), y2 + 10 * math.sin(a + da), color=color, width=2)
    if label:
        S.text((x1 + x2) / 2, (y1 + y2) / 2 - 6, label, size=10, anchor="middle", fill=S.MUTED)


def block(x, y, w, h, title, lines, fill="#fff8dc"):
    S.rect(x, y, w, h, fill=fill, width=1.8, rx=6)
    S.text(x + w / 2, y + 20, title, size=12, anchor="middle", weight="bold")
    for i, t in enumerate(lines):
        S.text(x + w / 2, y + 38 + i * 14, t, size=10, anchor="middle", fill=S.MUTED)


def sheet_overview():
    S.section(30, 40, 1620, 470, "BLOCK DIAGRAM")
    block(50, 120, 170, 90, "Host USB-C (J1)", ["ESD D2 · VBUS sensed only", "sheet 3"], fill="#f3f3f3")
    block(270, 120, 170, 90, "USB2422 hub (U7)", ["self-powered, 2 fixed ports", "sheet 4"])
    block(500, 70, 190, 90, "LAN9500Ai (U1)", ["smsc95xx → eth2", "internal PHY · sheet 5"])
    block(500, 230, 190, 90, "CP2102N (U8)", ["cp210x → /dev/nessum-mgmt", "sheet 4"])
    block(780, 70, 190, 90, "LAN8720AI (U11)", ["RMII PHY, REF_CLK in", "sheet 6"])
    block(780, 330, 190, 60, "50 MHz osc (Y2)", ["REF_CLK → U11 + U2 · sheet 6"])
    block(1060, 120, 190, 140, "MLKHN2601DM (U2)", ["Gen4-BPL Nessum", "Multihop · 800 Ω RX", "RISC-V, AES-128",
                                                   "sheet 7"])
    block(1060, 330, 190, 70, "SPI flash (U10)", ["2–4 MB firmware · sheet 7"])
    block(1300, 120, 160, 90, "Line interface", ["T1 · C3/C4 · D1 · sheet 8"])
    block(1490, 120, 140, 90, "J2 field pair", ["RS-485 pair or", "24 V AC/DC cable"], fill="#f3f3f3")
    block(50, 330, 330, 130, "Power (sheets 2, 3)", ["24 V AC/DC (J5) → bridge → U12 LM5180",
                                                    "isolated flyback → +5V → U5 → +3V3",
                                                    "U1/U11/U2 analog via ferrites",
                                                    "U1 1.8 V, U2 1.8/0.9 V on-chip"], fill="#fdecea")
    arrow(220, 165, 270, 165, "USB HS")
    arrow(440, 150, 500, 115)
    arrow(440, 180, 500, 275)
    arrow(690, 115, 780, 115, "PHY-to-PHY")
    arrow(970, 130, 1060, 160)
    S.text(1015, 120, "RMII+MDIO", size=10, anchor="middle", fill=S.MUTED)
    arrow(970, 350, 1060, 250)
    arrow(820, 330, 820, 160)
    arrow(690, 290, 1060, 240)
    S.text(700, 312, "UART + RST/INT", size=10, fill=S.MUTED)
    arrow(1155, 260, 1155, 330)
    S.text(1165, 300, "SPI", size=10, fill=S.MUTED)
    arrow(1250, 165, 1300, 165)
    S.text(1275, 155, "AFE", size=10, anchor="middle", fill=S.MUTED)
    arrow(1460, 165, 1490, 165)
    S.line(1380, 225, 1380, 300, color="#b3261e", width=1.6, dash="6 5")
    S.text(1380, 315, "isolation (T1)", size=10, anchor="middle", fill="#b3261e")
    S.text(420, 480, "Linux sees eth2 (smsc95xx, carrier = on-board PHY link) and /dev/nessum-mgmt (cp210x). "
           "No firmware of our own on the board.", size=11, fill=S.INK)

    S.section(30, 530, 520, 440, "SHEET INDEX")
    table(50, 570, [50, 420], [["#", "Sheet"]] + [[n, t] for n, _, t in SHEETS], size=11, row_h=22)

    S.section(570, 530, 520, 440, "POWER BUDGET (estimate)")
    table(590, 570, [220, 120, 140], [
        ["Load", "Typ. (W)", "Source"],
        ["MLKHN2601DM", "0.27", "Gen4-BPL brief"],
        ["LAN9500Ai + int. PHY", "~0.55", "estimate (R-P1)"],
        ["LAN8720AI + 50 MHz osc", "~0.17", "estimate"],
        ["USB2422", "~0.15", "estimate"],
        ["CP2102N, flash, EEPROM", "~0.05", "estimate"],
        ["LEDs (3)", "~0.03", ""],
        ["Buck loss (~10 %)", "~0.11", ""],
        ["Flyback + bridge (~20 %)", "~0.33", "Design 1: 86 %"],
        ["Total from 24 V", "~1.6–1.8", "≈ 75 mA at 24 V DC"],
    ], size=11, row_h=22)
    S.text(590, 812, "USB VBUS carries no load (sense only). U12 is rated 5 W.", size=10, fill=S.MUTED)
    S.text(590, 827, "Measure on the first boards.", size=10, fill=S.MUTED)

    S.section(1110, 530, 540, 440, "REVISIONS")
    table(1130, 570, [70, 100, 330], [
        ["Rev", "Date", "Change"],
        ["0.1", "2026-11-30", "v2.0 architecture sheet, assumptions A1–A8"],
        ["0.2", "2026-11-30", "checked against the Gen4-BPL brief"],
        ["0.3", "2026-11-30", "assumption review: PHY-to-PHY (R-E1),"],
        ["", "", "TVS 40 V (R-L1), buck (R-P2), 7 sheets"],
        ["0.4", "2026-11-30", "datasheet pin numbers on every IC but U2"],
        ["", "", "(NDA); pin-coverage ERC; fixes from the"],
        ["", "", "datasheets: USB2422 straps (R-U6), CP2102N"],
        ["", "", "(R-U7), AX88772C pins + EEPROM (R-E7),"],
        ["", "", "LAN8720A REF_CLK In (R-E6); 8 sheets"],
        ["0.5", "2026-11-30", "external 24 V AC/DC supply (J5), isolated"],
        ["", "", "LM5180 flyback, VBUS sensed only, R-U1"],
        ["", "", "closed, isolation ERC; 9 sheets"],
        ["0.6", "2026-11-30", "UL 60730-1 / CE review (COMPLIANCE.md):"],
        ["", "", "SMCJ40CA input TVS, L7 CM choke, L4 fitted,"],
        ["", "", "USB2422-I, ratings and label defined"],
        ["0.7", "2026-11-30", "−40…+70 °C: AX88772CLF (0…70 °C) →"],
        ["", "", "LAN9500Ai; temperature-rated passives,"],
        ["", "", "X7R/X7S, polymer bulk; grade check (R-T1)"],
        ["0.8", "2026-11-30", "BOM with manufacturer part numbers +"],
        ["", "", "purchasing BOM; 25 MHz oscillator for U1"],
    ], size=10, row_h=20)


# ============================================================================ main
def main():
    frame("2", "24 V AC/DC input, isolated 5 V", [
        "1. CHANGED in rev 0.5: the adapter runs from an external 24 V AC or DC supply at J5 (either polarity),",
        "   ~1.8 W typical. USB VBUS is only sensed (sheet 3), so the board is a genuinely self-powered device.",
        "2. The field side (VPRI, PGND) is isolated from the host GND by T2, as T1 isolates the line. 24 V AC",
        "   transformers often earth one leg and the host earths USB GND: a non-isolated bridge would short a",
        "   rectifier diode through the USB cable. The ERC rejects any DC path from PGND/VPRI to GND (R-P4).",
        "3. L7 (common mode) + L5/L6 (differential) + C80/C81 filter the input (CE conducted emissions, C-E2).",
        "   If J5 shares the PLC pair, L5/L6 must stay high-impedance over 2–28 MHz (R-L7).",
        "4. U12 per TI LM5180 Design 1; D17 clamps +5V at 5.6 V, under the TLV62569's 6 V maximum.",
        "5. C85 (DNP): Y-capacitor across the barrier, fit only if EMC tests need it. D8 SMCJ40CA for surge (C-E3).",
        "6. Supply only from a SELV source (US: NEC Class 2). All circuits are SELV: Class III, no PE (C-S1).",
    ], sheet_power_input)
    frame("3", "USB-C, ESD, 3.3 V buck", [
        "1. Self-powered USB device: +5V comes from the isolated flyback (sheet 2). USB VBUS only feeds the sense",
        "   inputs (hub VBUS_DET, CP2102N VBUS, D2): ~0.1 mA, C6 100 nF.",
        "2. Nothing on the board drives VBUS. Without VBUS the hub keeps its D+ pull-up off (VBUS_DET, sheet 4).",
        "3. TLV62569 from +5V → +3V3 (3.31 V), 2 A part for a ~0.4 A load.",
        "4. USB-C sink only (5.1 kΩ on CC1/CC2), SBU unused. A USB-A plug variant drops R1/R2.",
        "5. SHELL → CHASSIS; CHASSIS → GND via R3 1 MΩ ∥ C5 4.7 nF. H1/H2 bond CHASSIS (sheet 9).",
        "6. D18 (DNP, bench only): runs the board from USB VBUS without 24 V. It then draws ~0.3 A from VBUS",
        "   while reporting self-powered — engineering use only.",
        "7. Pin numbers: U5 TI SLVSDG1C (SOT23-5); D2 USBLC6-2SC6 (SOT23-6). J1 per the USB-C 16P pinout.",
    ], sheet_usb_3v3)
    frame("4", "USB hub and management UART", [
        "1. USB2422 supports only its internal default configuration plus the NON_REM straps (DS §4.1). With",
        "   CFG_SEL = 0 it reports SELF-powered — true since rev 0.5 (24 V supply, sheet 2), R-U1 closed.",
        "2. NON_REM[1:0] = 10 → ports 1 and 2 non-removable (11 is RESERVED, rev 0.3 had it wrong — R-U6).",
        "   Pin 17 is NON_REM0 at reset and SUSP_IND after it: never tie it straight to VDD33 (DS).",
        "3. No port power switching: PRTPWR1/2 NC (BC_EN1 internal pull-down = no charging), OCS1/2_N NC",
        "   (internal pull-ups). Pin 6 NC: no trace (DS). VBUS_DET: 2:1 divider, 100k/100k (DS).",
        "4. CP2102N-A02: VREGIN = VDD = VIO = +3V3 (regulator unused), RSTb 1 kΩ pull-up, VBUS through the",
        "   22.1k/47.5k divider of the self-powered connection diagram (R-U7). Config: GPIO.0 push-pull high.",
        "5. R22/R23 0 Ω: remove to cut host access to the Nessum UART if the IC cannot lock its key (M1/M2).",
    ], sheet_hub)
    frame("5", "USB-Ethernet bridge (LAN9500Ai)", [
        "1. CHANGED in rev 0.7: the AX88772CLF exists only as a 0…70 °C part (DS V1.31 §8), so it cannot meet",
        "   −40…+70 °C. U1 is now the Microchip LAN9500Ai (−40…+85 °C, DS00001875D), in-kernel smsc95xx (0424:9e00).",
        "2. It uses its INTERNAL PHY (PHY_SEL = 0): smsc95xx (6.6) connects it via phylib at address 1 and refuses",
        "   to bind without a PHY — the same reason as R-E1, so the PHY-to-PHY link to U11 stays (sheet 6).",
        "3. U4 93LC56A x8 (DS: x8 organisation required). smsc95xx reads the MAC from bytes 01h–06h at bind and",
        "   writes it to the chip; the factory writes only those bytes (sheet 9). No A5h signature → HW defaults.",
        "4. Carrier in Linux = the on-board PHY link (up once both PHYs negotiate 100FD, sheet 6).",
    ], sheet_usb_ethernet)
    frame("6", "PHY-to-PHY link, RMII PHY, 50 MHz REF_CLK", [
        "1. U11 LAN8720AI is the RMII PHY the MLKHN2601DM expects (brief block diagram: 'Ether PHY'). It",
        "   answers MDIO at address 0. The MLKHN2601DM is the RMII MAC and MDIO master (sheet 7).",
        "2. CHANGED in rev 0.4: REF_CLK In mode. Y2 50 MHz feeds U11 XTAL1/CLKIN (R55) and U2 REF_CLK (R56).",
        "   The datasheet flags REF_CLK Out mode (rev 0.3) as not RMII-compliant (DS §3.7.4.2) — R-E6.",
        "3. PHY-to-PHY without magnetics: C42–C45 AC coupling, R40–R47 bias. Since rev 0.7 both ends are",
        "   Microchip current-mode PHYs (LAN9500Ai internal, LAN8720AI). Validate the link on the eval set-up (R-E3).",
        "4. NESSUM_PHY_RST_N → R51 (DNP): lets the MLKHN2601DM firmware reset U11 if it needs to.",
    ], sheet_rmii_phy)
    frame("7", "Nessum IC and firmware flash", [
        "1. MLKHN2601DM pin names are FUNCTIONAL placeholders: the brief has no pinout (datasheet under NDA, M8).",
        "   Interfaces per the brief: RMII MAC, 3 UARTs, SPI flash I/F, JTAG, GPIO; single 3.3 V, on-chip DC-DC.",
        "2. RMII from U11 (sheet 6): REF_CLK from Y2 through R56; U2 is the MAC and the MDIO master.",
        "3. UART0 = command interface to the host (assumed; which UART is M4). UART1 + JTAG → J4 debug pads.",
        "4. U10 holds the MegaChips firmware (2–4 MB). If the network key lands in U10 in clear, anyone who",
        "   reads U10 gets the common key — the key must live in OTP or be encrypted with an OTP key (M1).",
        "5. NESSUM_RST_N: R60/C62 power-on delay, driven by CP2102N GPIO.0 (sheet 4) and J3 pin 7.",
        "6. U10 pins: Winbond W25Q32JV rev G (SOIC 208-mil, JEDEC order). Check availability at rev A (R-N8).",
    ], sheet_nessum)
    frame("8", "Line interface", [
        "1. AFE coupling network (R90–R93, C90/C91) is a placeholder: values and topology from the MegaChips",
        "   reference design (M8). Line driver and 800 Ω RX termination are on-chip (brief).",
        "2. T1: 2–28 MHz signal transformer, ratio per reference design, ≥ 1.5 kVrms between windings.",
        "3. C3/C4 100 nF ≥ 100 V block 24 V DC and 50/60 Hz and must survive the D1 clamp (~65 V).",
        "4. D1 SMBJ40CA: 40 V standoff. 24 V AC +10 % peaks at 37.3 V, so a 36 V part would leak (R-L1).",
        "5. Rev 0.6: L4 CM choke FITTED (CE line-port emissions, C-E1); R94/R95 bypass DNP. D3 GDT (DNP) outdoors.",
        "   L4/D3 pin numbers are generic: confirm against the chosen parts.",
        "6. Use the ×1 channel (2–28 MHz). EN50561-1 (brief) covers in-home mains PLC; field wiring needs its own",
        "   EMC plan (CISPR 32 conducted on the line port) — R-L3.",
    ], sheet_line)
    frame("9", "Test, programming, mechanical, configuration", [
        "1. J3: program U10 in circuit with NESSUM_RST_N held low, or fit pre-programmed flash.",
        "2. J4 (DNP): MLKHN2601DM UART1 + JTAG for engineering units only. JTAG must be disabled/locked in",
        "   production if the IC supports it (key protection, M2).",
        "3. H1/H2 bond CHASSIS (USB shield, GDT) to the enclosure; H3/H4 NPTH. PGND is never bonded to CHASSIS.",
        "4. The configuration checklist is what the factory station must write and verify per unit.",
        "5. pins-v2.csv lists every IC pin: number, datasheet name, net, and the datasheet it came from.",
        "6. Rating label (docs/v2/COMPLIANCE.md C-S8): 24 V~ 50/60 Hz / 24 V⎓, 2 W; Class III, SELV/Class 2 supply only;",
        "   Tamb −40…+70 °C; software class A; model, serial, MAC; CE + WEEE marks; UL mark once listed.",
        "7. BOM with manufacturer part numbers: bom-v2.csv (per function), bom-v2-purchase.csv (per MPN), docs/v2/BOM.md.",
    ], sheet_test)
    frame("1", "Overview", [
        "1. 9 sheets generated from one model (hardware/v2/netlib.py): sheets, BOMs with MPNs, netlist, pin table.",
        "2. ERC on every run: no single-connection nets, no unconnected parts, no duplicate designators,",
        "   every pin of every numbered IC on its symbol exactly once, and no DC path across the isolation",
        "   barrier (field nets VPRI/PGND/LINE_A/LINE_B vs. host GND; only T1, T2, C85, D3 may cross).",
        "3. Pin numbers from the downloaded datasheets on all ICs (sheet 9 lists them) except U2 MLKHN2601DM,",
        "   whose pinout is under NDA (functional symbol).",
        "4. Review of every assumption: docs/v2/REVIEW.md. UL 60730-1 / CE review: docs/v2/COMPLIANCE.md.",
        "5. Not for layout until rev A (U2 pinout, footprints, MegaChips reference design).",
    ], sheet_overview)
    D.barrier("T1", "T2", "C85", "D3")   # parts that cross the isolation barrier on purpose
    errors = D.erc() + temperature_errors() + sourcing_errors()
    if errors:
        print("ERC FAILED:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 1
    D.write_bom(os.path.join(HERE, "bom-v2.csv"), mpn_for)
    D.write_purchase(os.path.join(HERE, "bom-v2-purchase.csv"), mpn_for)
    D.write_netlist(os.path.join(HERE, "netlist-v2.csv"))
    D.write_pins(os.path.join(HERE, "pins-v2.csv"))
    numbered = sum(1 for p in D.parts.values() if p.pin_count)
    fitted = [p for p in D.parts.values() if p.fitted]
    tally = {}
    for p in fitted:
        st = mpn_for(p)[3]
        tally[st] = tally.get(st, 0) + 1
    print("sourcing (fitted parts): " + ", ".join(f"{k} {v}" for k, v in sorted(tally.items())))
    print(f"ERC ok: {len(D.parts)} parts, {len(D.nets())} nets, {numbered} ICs with datasheet pin numbers; "
          f"functional only: {', '.join(D.functional_parts())}; all graded {REQUIRED[0]}…+{REQUIRED[1]} °C or wider")
    return 0


if __name__ == "__main__":
    sys.exit(main())
