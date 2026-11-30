#!/usr/bin/env python3
"""Generate the v2.0 board schematic set, BOM and netlist (rev 0.3).

    python3 hardware/v2/gen_board.py

Writes hardware/v2/sheets/sheet<N>-<name>.svg (7 sheets), hardware/v2/bom-v2.csv and
hardware/v2/netlist-v2.csv from one model (netlib.py), after an electrical-rule check
(every net has at least two connections, no duplicate designators, no part without
connections). Exits non-zero if the check fails.

Design: option C with the MegaChips MLKHN2601DM, with the review fixes of
docs/v2/REVIEW.md. The most important one is that the AX88772C runs with its internal
PHY, linked PHY-to-PHY to a LAN8720A RMII PHY in front of the MLKHN2601DM, because the
in-kernel asix driver needs a real PHY.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))

import schlib as S  # noqa: E402
from netlib import D, chip, connector, crystal, decaps, flag, mech, notes_box, series, single, table, two  # noqa: E402

DATE = "2026-11-30"
REV = "rev 0.3"
OUT = os.path.join(HERE, "sheets")
SHEETS = [
    ("1", "overview", "Overview, block diagram, sheet index"),
    ("2", "power", "USB-C input, protection, 3.3 V"),
    ("3", "usb-hub-mgmt", "USB hub and management UART"),
    ("4", "ethernet", "USB-Ethernet bridge and PHY-to-PHY link"),
    ("5", "nessum", "Nessum IC and firmware flash"),
    ("6", "line", "Line interface"),
    ("7", "test-config", "Test, programming, mechanical, configuration"),
]
N = len(SHEETS)


def frame(num, heading, notes, draw):
    name, title = next((s[1], s[2]) for s in SHEETS if s[0] == num)
    D.sheet = num
    S.begin(f"Nessum Adapter v2.0 {REV} - sheet {num}: {title}")
    draw()
    notes_box(notes)
    S.draw_title_block(f"v2.0 {REV} — {heading}", "MegaChips MLKHN2601DM · hub + AX88772C + LAN8720A + CP2102N",
                       "v2/gen_board.py", DATE, f"{num} / {N}")
    os.makedirs(OUT, exist_ok=True)
    S.save(os.path.join(OUT, f"sheet{num}-{name}.svg"))


# ============================================================================ sheet 2
def sheet_power():
    S.section(30, 40, 760, 930, "USB-C INPUT · ESD · VBUS PROTECTION · INDICATOR")
    connector(90, 110, "J1", "USB-C receptacle (USB 2.0, 16P)", "USB-C 16P SMT", "Host connection", [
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
    two("F", 420, 140, "F1", "PTC 0.5 A hold", "1206", "VBUS fault limit", "VBUS", "VBUS_PTC")
    two("FB", 620, 140, "FB1", "600R@100M", "0603, 1 A", "VBUS filter", "VBUS_PTC", "VBUS_F")
    chip(470, 250, 150, "D2", "USBLC6-2SC6", "SOT-23-6", "USB ESD protection",
         [("I/O1", "USB_DP"), ("I/O2", "USB_DN")], [("VBUS", "VBUS_F"), ("GND", "GND")])
    two("R", 120, 430, "R1", "5.1k 1%", "0402", "USB-C sink CC pull-down", "USB_CC1", "GND")
    two("R", 230, 430, "R2", "5.1k 1%", "0402", "USB-C sink CC pull-down", "USB_CC2", "GND")
    two("R", 400, 430, "R3", "1M", "0603", "Shield bleed to GND", "CHASSIS", "GND")
    two("C", 510, 430, "C5", "4.7nF 250V", "1206 X7R", "Shield RF bond to GND", "CHASSIS", "GND")
    S.text(60, 520, "USB 2.0 HS device behind a USB-C receptacle (sink, 5.1 kΩ on CC1/CC2).", size=10, fill=S.MUTED)
    S.text(60, 535, "Shield: R3 ∥ C5 to GND, no DC ground loop to the host.", size=10, fill=S.MUTED)
    S.text(60, 550, "Route USB_DP/USB_DN as 90 Ω differential; D2 next to J1.", size=10, fill=S.MUTED)
    S.line(30, 600, 790, 600, color="#c9ced6", width=1, dash="4 4")
    S.text(42, 622, "POWER INDICATOR · TEST POINTS", size=12, weight="bold", fill=S.MUTED)
    series(120, 700, ("R", "R6", "1k", "0402", "Power LED resistor", "+3V3", "LED_PWR"),
           ("LED", "D5", "green", "0603", "Power LED", "LED_PWR", "GND"), gap=80)
    single("TP1", "test point", "TP 1.0 mm pad", "Test point", "VBUS_F", 400, 700)
    single("TP2", "test point", "TP 1.0 mm pad", "Test point", "+3V3", 400, 760)
    single("TP3", "test point", "TP 1.0 mm pad", "Test point", "GND", 400, 820)

    S.section(820, 40, 830, 930, "5 V → 3.3 V BUCK (all ICs run from +3V3)")
    chip(1080, 120, 170, "U5", "TLV62569DBV", "SOT-23-5", "Buck 5 V → 3.3 V, 2 A",
         [("VIN", "VBUS_F"), ("EN", "VBUS_F"), ("GND", "GND")], [("SW", "BUCK_SW"), ("FB", "BUCK_FB")])
    two("L", 1500, 152, "L1", "2.2µH 2A", "2520, Isat ≥ 2 A", "Buck inductor", "BUCK_SW", "+3V3")
    decaps(880, 330, "VBUS_F", [("C1", "10µF 10V", "0805 X5R"), ("C6", "100nF", "0402 X7R")], pitch=90)
    two("C", 1150, 330, "C2", "22µF 6.3V", "0805 X5R", "Buck output", "+3V3", "GND")
    two("C", 1240, 330, "C7", "22µF 6.3V", "0805 X5R", "Buck output", "+3V3", "GND")
    two("R", 1380, 330, "R4", "100k 1%", "0402", "Feedback divider (top)", "+3V3", "BUCK_FB")
    two("R", 1380, 450, "R5", "22.1k 1%", "0402", "Feedback divider (bottom)", "BUCK_FB", "GND", side_a="left")
    two("C", 1540, 330, "C8", "22pF", "0402 C0G", "Feed-forward (optional)", "+3V3", "BUCK_FB", fitted=False)
    S.text(850, 560, "Vout = 0.6 V × (1 + R4/R5) = 3.31 V. 100 % duty mode keeps +3V3 down to ~3.5 V VBUS.",
           size=10, fill=S.MUTED)
    S.text(850, 575, "VIN abs. max 6 V: keep F1/FB1/C1; measure hot-plug ringing (review R-P2).", size=10,
           fill=S.MUTED)
    S.text(850, 590, "Load ≈ 0.3–0.4 A at 3.3 V (sheet 1 budget); a 2 A part leaves margin.", size=10,
           fill=S.MUTED)
    S.text(850, 605, "Layout: C1/C6 and C2/C7 tight to U5; keep the SW node small, away from USB pairs.",
           size=10, fill=S.MUTED)


# ============================================================================ sheet 3
def sheet_hub():
    S.section(30, 40, 1000, 930, "USB 2.0 HUB  (U7 USB2422: port 1 → AX88772C, port 2 → CP2102N)")
    chip(330, 100, 300, "U7", "USB2422", "SQFN-24 4×4, EP", "2-port USB 2.0 HS hub", [
        ("USBDP_UP", "USB_DP"), ("USBDM_UP", "USB_DN"), None,
        ("XTALIN", "HUB_XI"), ("XTALOUT", "HUB_XO"), None,
        ("RBIAS", "HUB_RBIAS"), ("RESET_N", "HUB_RESET_N"), ("VBUS_DET", "HUB_VBUS_DET"), None,
        ("VDD33", "+3V3"), ("VDDA33", "+3V3"), ("CRFILT", "HUB_CRFILT"), ("VSS / EP", "GND"),
    ], [
        ("USBDP_DN1", "HUB_DN1_DP"), ("USBDM_DN1", "HUB_DN1_DN"),
        ("USBDP_DN2", "HUB_DN2_DP"), ("USBDM_DN2", "HUB_DN2_DN"), None,
        ("PRTPWR1", "NC"), ("PRTPWR2", "NC"), ("OCS1_N", "HUB_OCS1_N"), ("OCS2_N", "HUB_OCS2_N"), None,
        ("SUSP_IND/LOCAL_PWR/NON_REM0", "HUB_NON_REM0"), ("SMBDATA/NON_REM1", "HUB_NON_REM1"),
        ("SMBCLK/CFG_SEL0", "HUB_CFG_SEL0"), ("HS_IND/CFG_SEL1", "HUB_CFG_SEL1"), ("TEST", "GND"),
    ], bottom_note="pin names per the USB2422 / USB251x family; confirm at rev A (DS §2.5)")
    crystal(170, 560, "Y4", "24MHz", "3225, ±50 ppm, CL 12 pF", "HUB_XI", "HUB_XO", ("C10", "C11"), "18pF")
    two("R", 90, 700, "R10", "12k 1%", "0402", "Hub USB bias resistor", "HUB_RBIAS", "GND", side_a="right")
    two("C", 240, 700, "C12", "1µF", "0402 X5R", "Hub core regulator filter", "HUB_CRFILT", "GND")
    two("R", 400, 600, "R11", "10k", "0402", "Hub reset pull-up (RC POR)", "+3V3", "HUB_RESET_N")
    two("C", 400, 720, "C17", "100nF", "0402 X7R", "Hub reset delay", "HUB_RESET_N", "GND", side_a="left")
    two("R", 560, 600, "R12", "47k", "0402", "VBUS_DET divider (top)", "VBUS_F", "HUB_VBUS_DET")
    two("R", 560, 720, "R13", "100k", "0402", "VBUS_DET divider (bottom)", "HUB_VBUS_DET", "GND", side_a="left")
    for i, (ref, net, up, func) in enumerate([
            ("R14", "HUB_NON_REM0", True, "Strap: port 1 non-removable"),
            ("R15", "HUB_NON_REM1", True, "Strap: port 2 non-removable"),
            ("R16", "HUB_CFG_SEL0", False, "Strap: internal default config"),
            ("R18", "HUB_OCS1_N", True, "Over-current input pull-up"),
            ("R19", "HUB_OCS2_N", True, "Over-current input pull-up"),
            ("R17", "HUB_CFG_SEL1", False, "Strap: internal default config")]):
        x = 680 + (i % 3) * 130
        y = 600 if i < 3 else 780
        if up:
            two("R", x, y, ref, "10k", "0402", func, "+3V3", net)
        else:
            two("R", x, y, ref, "10k", "0402", func, net, "GND", side_a="left")
    decaps(110, 880, "+3V3", [("C13", "100nF", "0402 X7R"), ("C14", "100nF", "0402 X7R"),
                              ("C15", "100nF", "0402 X7R"), ("C16", "4.7µF", "0603 X5R")])

    S.section(1050, 40, 600, 930, "MANAGEMENT UART  (U8 CP2102N → /dev/nessum-mgmt)")
    chip(1250, 100, 190, "U8", "CP2102N-A02-GQFN24", "QFN-24 4×4, EP", "USB-UART bridge (cp210x)", [
        ("D+", "HUB_DN2_DP"), ("D-", "HUB_DN2_DN"), ("VBUS", "CP_VBUS"), ("RSTb", "CP_RST_N"), None,
        ("VDD", "+3V3"), ("VREGIN", "+3V3"), ("VIO", "+3V3"), ("GND / EP", "GND"),
    ], [
        ("TXD", "CP_TXD"), ("RXD", "CP_RXD"), ("RTS", "NC"), ("CTS", "NC"), None,
        ("GPIO.0", "NESSUM_RST_N"), ("GPIO.1", "NESSUM_INT"), ("GPIO.2", "NC"), ("GPIO.3", "NC"),
        ("SUSPEND", "NC"), ("SUSPENDb", "NC"),
    ], name="CP2102N", bottom_note="QFN-24 pin set; confirm names at rev A")
    two("R", 1200, 560, "R22", "0R", "0402", "UART link (remove to isolate)", "CP_TXD", "NESSUM_UART_RX",
        vertical=False)
    two("R", 1200, 640, "R23", "0R", "0402", "UART link (remove to isolate)", "NESSUM_UART_TX", "CP_RXD",
        vertical=False)
    two("R", 1440, 560, "R20", "47k", "0402", "CP2102N VBUS sense divider (top)", "VBUS_F", "CP_VBUS")
    two("R", 1440, 680, "R21", "100k", "0402", "CP2102N VBUS sense divider (bottom)", "CP_VBUS", "GND",
        side_a="left")
    two("R", 1560, 560, "R24", "10k", "0402", "CP2102N reset pull-up", "+3V3", "CP_RST_N")
    decaps(1110, 880, "+3V3", [("C20", "1µF", "0402 X5R"), ("C21", "100nF", "0402 X7R"),
                               ("C24", "100nF", "0402 X7R")])


# ============================================================================ sheet 4
def sheet_ethernet():
    S.section(30, 40, 570, 600, "USB-ETHERNET BRIDGE  (U1 AX88772C, internal PHY → eth2)")
    chip(200, 100, 220, "U1", "AX88772CLF", "LQFP-64 7×7", "USB 2.0 to 10/100 Ethernet (asix driver)", [
        ("USB_DP", "HUB_DN1_DP"), ("USB_DM", "HUB_DN1_DN"), None,
        ("XTAL25I", "AX_XI"), ("XTAL25O", "AX_XO"), None,
        ("EECS", "EE_CS"), ("EECK", "EE_CLK"), ("EEDI", "EE_DI"), ("EEDO", "EE_DO"), None,
        ("VCC33 (all)", "+3V3"), ("VCC33A", "+3V3_AX_A"), ("V18 core out", "AX_VCORE"),
        ("RSET (bias)", "AX_RSET"), ("GND", "GND"),
    ], [
        ("TXOP", "AX_TXP"), ("TXON", "AX_TXN"), ("RXIP", "AX_RXP"), ("RXIN", "AX_RXN"), None,
        ("LED0", "AX_LED0"), ("LED1", "NC"), None,
        ("ext. MII/RMII", "NC"), ("GPIO0-2", "NC"), ("TEST", "GND"),
    ], name="ASIX AX88772C", bottom_note="internal-PHY mode (NOT Reverse-RMII); names per DS")

    S.section(620, 40, 460, 600, "PHY-TO-PHY LINK  (on-board, no magnetics)")
    for i, (ref, a, b) in enumerate([("C42", "AX_TXP", "PHY_RXP"), ("C43", "AX_TXN", "PHY_RXN"),
                                     ("C44", "AX_RXP", "PHY_TXP"), ("C45", "AX_RXN", "PHY_TXN")]):
        two("C", 850, 110 + i * 70, ref, "100nF", "0402 X7R", "PHY-to-PHY AC coupling", a, b, vertical=False)
    for i, (ref, net) in enumerate([("R40", "AX_TXP"), ("R41", "AX_TXN"), ("R42", "AX_RXP"), ("R43", "AX_RXN"),
                                    ("R44", "PHY_TXP"), ("R45", "PHY_TXN"), ("R46", "PHY_RXP"),
                                    ("R47", "PHY_RXN")]):
        x = 680 + (i % 4) * 100
        y = 420 if i < 4 else 540
        two("R", x, y, ref, "49.9R 1%", "0402", "Line bias (current-mode PHY)", "+3V3", net, side_b="right")
    S.text(640, 625, "Crossed pairs: TX→RX both ways. Bias per both PHY app notes; validate on eval (R-E3).",
           size=10, fill=S.MUTED)

    S.section(1100, 40, 550, 930, "RMII PHY  (U11 LAN8720A, 50 MHz REF_CLK source)")
    chip(1290, 100, 200, "U11", "LAN8720AI-CP", "QFN-24 4×4, EP", "10/100 RMII Ethernet PHY", [
        ("TXP", "PHY_TXP"), ("TXN", "PHY_TXN"), ("RXP", "PHY_RXP"), ("RXN", "PHY_RXN"), None,
        ("XTAL1/CLKIN", "PHY_XI"), ("XTAL2", "PHY_XO"), ("RBIAS", "PHY_RBIAS"), None,
        ("VDD1A", "+3V3_PHY_A"), ("VDD2A", "+3V3_PHY_A"), ("VDDCR", "PHY_VDDCR"), ("VDDIO", "+3V3"),
        ("GND / EP", "GND"),
    ], [
        ("RXD0/MODE0", "RMII_RXD0"), ("RXD1/MODE1", "RMII_RXD1"), ("CRS_DV/MODE2", "RMII_CRS_DV"),
        ("RXER/PHYAD0", "PHY_RXER"), ("TXEN", "RMII_TX_EN"), ("TXD0", "RMII_TXD0"), ("TXD1", "RMII_TXD1"),
        ("nINT/REFCLKO", "PHY_REFCLKO"), ("MDIO", "RMII_MDIO"), ("MDC", "RMII_MDC"), ("nRST", "PHY_RST_N"),
        ("LED1/REGOFF", "PHY_REGOFF"), ("LED2/nINTSEL", "PHY_NINTSEL"),
    ], name="LAN8720AI", bottom_note="industrial grade; names per DS")
    crystal(1210, 560, "Y5", "25MHz", "3225, ±50 ppm, CL 12 pF", "PHY_XI", "PHY_XO", ("C48", "C49"), "18pF")
    two("R", 1400, 560, "R48", "12.1k 1%", "0402", "PHY bias resistor", "PHY_RBIAS", "GND", side_a="right")
    two("R", 1530, 560, "R55", "22R", "0402", "REF_CLK series (EMI)", "PHY_REFCLKO", "RMII_REF_CLK")
    two("R", 1500, 500, "R51", "0R", "0402", "PHY reset from Nessum GPIO (option)", "NESSUM_PHY_RST_N",
        "PHY_RST_N", vertical=False, fitted=False)
    two("C", 1150, 700, "C50", "1µF", "0402 X5R", "PHY core regulator output", "PHY_VDDCR", "GND")
    two("C", 1250, 700, "C51", "470pF", "0402 C0G", "PHY core regulator output", "PHY_VDDCR", "GND")
    two("R", 1370, 700, "R49", "1.5k", "0402", "MDIO pull-up", "+3V3", "RMII_MDIO")
    two("R", 1480, 700, "R50", "10k", "0402", "PHY reset pull-up (RC POR)", "+3V3", "PHY_RST_N")
    two("C", 1600, 700, "C56", "100nF", "0402 X7R", "PHY reset delay", "PHY_RST_N", "GND", side_a="left")
    two("R", 1150, 815, "R52", "10k", "0402", "Strap REGOFF=0 (internal 1.2 V on)", "PHY_REGOFF", "GND",
        side_a="right")
    two("R", 1280, 815, "R53", "10k", "0402", "Strap nINTSEL=0 (REF_CLK out)", "PHY_NINTSEL", "GND",
        side_a="right")
    two("R", 1400, 815, "R54", "10k", "0402", "Strap PHYAD0=0 (internal pull-down)", "PHY_RXER", "GND",
        side_a="right", fitted=False)
    two("C", 1540, 815, "C55", "100nF", "0402 X7R", "Decoupling (+3V3, U11 VDDIO)", "+3V3", "GND")
    two("FB", 1200, 920, "FB3", "120R@100M", "0603", "PHY analog supply filter", "+3V3", "+3V3_PHY_A")
    decaps(1360, 920, "+3V3_PHY_A", [("C52", "100nF", "0402 X7R"), ("C53", "100nF", "0402 X7R"),
                                     ("C54", "4.7µF", "0603 X5R")], pitch=95)

    S.section(30, 660, 1050, 310, "EEPROM · CLOCK · SUPPLIES · LED · REF_CLK OPTION")
    chip(110, 730, 120, "U4", "93LC56C", "SOIC-8", "AX88772C configuration EEPROM (x16)",
         [("CS", "EE_CS"), ("CLK", "EE_CLK"), ("DI", "EE_DI"), ("DO", "EE_DO")],
         [("VCC", "+3V3"), ("ORG", "+3V3"), ("NC", "NC"), ("VSS", "GND")],
         name="93LC56C-I/SN")
    crystal(400, 770, "Y1", "25MHz", "3225, ±50 ppm, CL 12 pF", "AX_XI", "AX_XO", ("C30", "C31"), "18pF")
    two("R", 540, 770, "R30", "per DS", "0402 1%", "AX88772C bias resistor", "AX_RSET", "GND", side_a="right")
    two("C", 650, 770, "C33", "1µF", "0402 X5R", "AX88772C core regulator output", "AX_VCORE", "GND")
    two("C", 740, 770, "C34", "100nF", "0402 X7R", "AX88772C core regulator output", "AX_VCORE", "GND")
    two("C", 830, 770, "C57", "100nF", "0402 X7R", "Y2 decoupling", "+3V3", "GND", fitted=False)
    two("FB", 960, 720, "FB2", "120R@100M", "0603", "AX88772C analog supply filter", "+3V3", "+3V3_AX_A")
    decaps(950, 820, "+3V3_AX_A", [("C40", "100nF", "0402 X7R"), ("C41", "1µF", "0402 X5R")], pitch=90)
    decaps(90, 910, "+3V3", [("C32", "100nF", "0402 X7R"), ("C35", "100nF", "0402 X7R"),
                             ("C36", "100nF", "0402 X7R"), ("C37", "100nF", "0402 X7R"),
                             ("C38", "100nF", "0402 X7R"), ("C39", "10µF", "0603 X5R")], pitch=58)
    series(520, 865, ("R", "R31", "1k", "0402", "AX88772C link/activity LED resistor", "+3V3", "AX_LED_A"),
           ("LED", "D6", "green", "0603", "Link/activity LED (USB-Ethernet side)", "AX_LED_A", "AX_LED0"),
           gap=60)
    chip(700, 875, 90, "Y2", "50MHz osc", "2520 oscillator, 3.3 V", "Alternative RMII REF_CLK source",
         [("OE", "+3V3"), ("VDD", "+3V3")], [("OUT", "OSC50_OUT"), ("GND", "GND")], fitted=False)
    two("R", 900, 952, "R56", "0R", "0402", "REF_CLK option link", "OSC50_OUT", "RMII_REF_CLK",
        vertical=False, fitted=False)


# ============================================================================ sheet 5
def sheet_nessum():
    S.section(30, 40, 1620, 930, "NESSUM IC  (U2 MLKHN2601DM: Gen4-BPL, Multihop, 800 Ω RX)  ·  FIRMWARE FLASH U10")
    chip(560, 100, 300, "U2", "MLKHN2601DM", "QFN-64, EP", "Nessum (HD-PLC4) communication IC", [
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
       bottom_note="pin names are FUNCTIONAL placeholders: no public pinout (datasheet under NDA, M8)")
    # left column: reset, interrupt, boot straps, LED
    two("R", 110, 170, "R60", "10k", "0402", "Nessum reset pull-up", "+3V3", "NESSUM_RST_N")
    two("C", 110, 290, "C62", "100nF", "0402 X7R", "Nessum reset delay", "NESSUM_RST_N", "GND", side_a="right")
    two("R", 260, 170, "R68", "10k", "0402", "NESSUM_INT pull-up", "+3V3", "NESSUM_INT")
    two("R", 110, 430, "R65", "10k", "0402", "Boot strap pull-down (per DS)", "NS_BOOT", "GND", fitted=False)
    two("R", 260, 430, "R66", "10k", "0402", "Boot strap pull-up (per DS)", "+3V3", "NS_BOOT", fitted=False)
    series(110, 600, ("R", "R67", "1k", "0402", "PLC link LED resistor", "NESSUM_LED", "LED_NS_A", False),
           ("LED", "D7", "yellow", "0603", "PLC link LED (firmware TBD)", "LED_NS_A", "GND", False), gap=80)
    S.text(60, 740, "R65/R66: boot-mode straps, values per", size=10, fill=S.MUTED)
    S.text(60, 754, "datasheet (unknown). D7/R67: fit once", size=10, fill=S.MUTED)
    S.text(60, 768, "the firmware drives a link-LED GPIO.", size=10, fill=S.MUTED)
    S.text(60, 790, "UART1 + JTAG go to the debug pads J4", size=10, fill=S.MUTED)
    S.text(60, 804, "(sheet 7, DNP).", size=10, fill=S.MUTED)

    # right: clock, DC-DC, supplies, flash
    crystal(1110, 130, "Y3", "31.25MHz", "3225, ±50 ppm, CL per DS", "NS_XI", "NS_XO", ("C60", "C61"), "per DS")
    two("L", 1150, 300, "L2", "2.2µH TBD", "2016, per DS", "Nessum DC-DC 1.8 V inductor", "NS_SW1", "NS_1V8")
    two("L", 1150, 380, "L3", "2.2µH TBD", "2016, per DS", "Nessum DC-DC 0.9 V inductor", "NS_SW2", "NS_0V9")
    decaps(1330, 300, "NS_1V8", [("C63", "10µF", "0603 X5R"), ("C65", "100nF", "0402 X7R")], pitch=80)
    decaps(1500, 300, "NS_0V9", [("C64", "10µF", "0603 X5R"), ("C66", "100nF", "0402 X7R")], pitch=80)
    decaps(1060, 500, "+3V3", [("C67", "100nF", "0402 X7R"), ("C68", "100nF", "0402 X7R"),
                               ("C69", "100nF", "0402 X7R"), ("C71", "100nF", "0402 X7R"),
                               ("C70", "10µF", "0603 X5R")], pitch=60)
    two("FB", 1420, 470, "FB4", "120R@100M", "0603", "Nessum analog supply filter", "+3V3", "+3V3_NS_A")
    decaps(1430, 560, "+3V3_NS_A", [("C72", "100nF", "0402 X7R"), ("C73", "4.7µF", "0603 X5R")], pitch=100)
    S.text(1040, 440, "DC-DC parts (L2/L3, C63–C66) per datasheet; values are placeholders.", size=10,
           fill=S.MUTED)

    chip(1180, 700, 170, "U10", "W25Q32JVSSIQ", "SOIC-8 208 mil", "SPI NOR flash 32 Mbit (Nessum firmware)",
         [("/CS", "FL_CS_N"), ("CLK", "FL_SCK"), ("DI (IO0)", "FL_MOSI"), ("DO (IO1)", "FL_MISO")],
         [("VCC", "+3V3"), ("/WP (IO2)", "FL_WP_N"), ("/HOLD (IO3)", "FL_HOLD_N"), ("GND", "GND")],
         name="W25Q32JV (2–4 MB class)")
    two("R", 1000, 860, "R64", "22R", "0402", "Flash clock series (EMI)", "FL_SCK_U", "FL_SCK", vertical=False)
    two("R", 1450, 870, "R61", "10k", "0402", "Flash /WP pull-up", "+3V3", "FL_WP_N")
    two("R", 1560, 870, "R62", "10k", "0402", "Flash /HOLD pull-up", "+3V3", "FL_HOLD_N")
    two("R", 1150, 900, "R63", "10k", "0402", "Flash /CS pull-up (deselected in reset)", "+3V3", "FL_CS_N",
        side_b="left")
    two("C", 1280, 900, "C74", "100nF", "0402 X7R", "Decoupling (+3V3, U10)", "+3V3", "GND")


# ============================================================================ sheet 6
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

    D.part("T1", "wideband 1:1 TBD", "SMD signal transformer", "Line coupling transformer, ≥1.5 kVrms")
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
    chip(1180, 560, 120, "L4", "CM choke", "SMD common-mode choke", "EMC option (fit instead of R94/R95)",
         [("1", "LINE_A_C"), ("3", "LINE_B_C")], [("2", "LINE_A"), ("4", "LINE_B")], fitted=False,
         name="CM choke (option)")
    two("R", 1260, 305, "R94", "0R", "1206", "Bypass of L4 (line A)", "LINE_A_C", "LINE_A", vertical=False)
    two("R", 1260, 365, "R95", "0R", "1206", "Bypass of L4 (line B)", "LINE_B_C", "LINE_B", vertical=False)
    two("TVS", 1420, 450, "D1", "SMBJ40CA", "SMB", "Line TVS, 40 V standoff, bidirectional", "LINE_A",
        "LINE_B", side_a="right", side_b="right")
    chip(1180, 720, 110, "D3", "GDT 3-electrode", "3-electrode GDT, 90 V", "Line surge to chassis (outdoor runs)",
         [("A", "LINE_A"), ("B", "LINE_B")], [("G", "CHASSIS")], fitted=False, name="GDT 90 V")
    connector(1530, 160, "J2", "2-pin 5.08 mm pluggable", "5.08 mm terminal block", "Field line connector",
              [("1", "LINE_A", "LINE_A"), ("2", "LINE_B", "LINE_B")], side="left")
    S.text(900, 860, "Medium: existing RS-485 twisted pair (daisy chain → 800 Ω RX variant) OR 24 V AC/DC cable.",
           size=10, fill=S.MUTED)
    S.text(900, 875, "No RS-485 transceivers may stay on the pair. 24 V loads need RF chokes (v1 spec §6.2).",
           size=10, fill=S.MUTED)
    S.text(900, 890, "D1 sits on the field side and sees the line voltage: 24 V AC +10 % peaks at 37.3 V.",
           size=10, fill=S.MUTED)


# ============================================================================ sheet 7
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
    S.text(50, 845, "50 Ω single-ended RMII (< 50 mm). Keep the isolation slot under T1 free of copper.",
           size=10, fill=S.MUTED)

    S.section(610, 40, 1040, 930, "CONFIGURATION THE BOARD NEEDS (factory station / straps)")
    table(630, 90, [210, 290, 520], [
        ["Device", "Setting", "Value / why"],
        ["U4 AX88772C EEPROM", "MAC address", "words 04h–06h (byte offset 0x08) — the asix driver reads it there"],
        ["", "bMaxPower", "≤ 100 mA — child of a bus-powered hub (R-U1)"],
        ["", "PHY mode", "internal PHY (default) — NOT Reverse-RMII (R-E1)"],
        ["", "VID:PID / strings", "0b95:772b kept (asix binds); product string optional"],
        ["U8 CP2102N", "Max power", "≤ 100 mA (R-U1)"],
        ["", "GPIO.0 / GPIO.1", "push-pull, reset state high (NESSUM_RST_N) / input (INT)"],
        ["", "Serial / strings", "factory-unique serial identifies the unit; strings optional"],
        ["U7 USB2422", "NON_REM[1:0]", "11 (R14/R15): both ports non-removable"],
        ["", "CFG_SEL[1:0]", "00 (R16/R17): internal default config, bus-powered"],
        ["U11 LAN8720AI", "nINTSEL / REGOFF", "0 / 0 (R53 / R52): 50 MHz REF_CLK out, 1.2 V regulator on"],
        ["", "PHYAD / MODE", "0 / 111 (internal pulls): address 0, auto-negotiation"],
        ["U2 MLKHN2601DM", "Firmware", "MegaChips image in U10 (J3 or pre-programmed)"],
        ["", "Network key", "programmed + locked by the factory station — storage TBD (M1/M2)"],
        ["", "Boot straps", "per datasheet (R65/R66, TBD)"],
    ], title="Configuration checklist", size=10, row_h=18)
    table(630, 430, [260, 760], [
        ["Rail", "Consumers"],
        ["VBUS → VBUS_F (5 V)", "U5 buck, D2, hub VBUS_DET divider, CP2102N VBUS sense"],
        ["+3V3 (U5, 2 A)", "U1, U2, U4, U7, U8, U10, U11, LEDs"],
        ["+3V3_AX_A / _PHY_A / _NS_A", "analog supplies of U1 / U11 / U2 via FB2 / FB3 / FB4"],
        ["AX_VCORE, PHY_VDDCR", "on-chip regulators of U1 / U11 (output capacitors only)"],
        ["NS_1V8, NS_0V9", "MLKHN2601DM on-chip DC-DC outputs (L2/L3)"],
    ], title="Power rails", size=10, row_h=18)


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
    block(50, 120, 170, 90, "Host USB-C (J1)", ["ESD D2 · PTC F1 · FB1", "sheet 2"], fill="#f3f3f3")
    block(270, 120, 170, 90, "USB2422 hub (U7)", ["bus-powered, 2 ports", "sheet 3"])
    block(500, 70, 190, 90, "AX88772C (U1)", ["asix → eth2", "internal PHY · sheet 4"])
    block(500, 230, 190, 90, "CP2102N (U8)", ["cp210x → /dev/nessum-mgmt", "sheet 3"])
    block(780, 70, 190, 90, "LAN8720AI (U11)", ["RMII PHY, 50 MHz REF_CLK", "sheet 4"])
    block(1060, 120, 190, 140, "MLKHN2601DM (U2)", ["Gen4-BPL Nessum", "Multihop · 800 Ω RX", "RISC-V, AES-128",
                                                   "sheet 5"])
    block(1060, 330, 190, 70, "SPI flash (U10)", ["2–4 MB firmware · sheet 5"])
    block(1300, 120, 160, 90, "Line interface", ["T1 · C3/C4 · D1 · sheet 6"])
    block(1490, 120, 140, 90, "J2 field pair", ["RS-485 pair or", "24 V AC/DC cable"], fill="#f3f3f3")
    block(50, 330, 300, 120, "Power (sheet 2)", ["VBUS 5 V → U5 TLV62569 → +3V3 (2 A)",
                                                 "U1/U11/U2 analog via ferrites",
                                                 "U2 makes its own 1.8 / 0.9 V"], fill="#fdecea")
    arrow(220, 165, 270, 165, "USB HS")
    arrow(440, 150, 500, 115)
    arrow(440, 180, 500, 275)
    arrow(690, 115, 780, 115, "PHY-to-PHY")
    arrow(970, 130, 1060, 160)
    S.text(1015, 120, "RMII+MDIO", size=10, anchor="middle", fill=S.MUTED)
    arrow(690, 275, 1060, 225, "UART + RST/INT")
    arrow(1155, 260, 1155, 330)
    S.text(1165, 300, "SPI", size=10, fill=S.MUTED)
    arrow(1250, 165, 1300, 165)
    S.text(1275, 155, "AFE", size=10, anchor="middle", fill=S.MUTED)
    arrow(1460, 165, 1490, 165)
    S.line(1380, 225, 1380, 300, color="#b3261e", width=1.6, dash="6 5")
    S.text(1380, 315, "isolation (T1)", size=10, anchor="middle", fill="#b3261e")
    S.text(420, 480, "Linux sees eth2 (asix, carrier = on-board PHY link) and /dev/nessum-mgmt (cp210x). "
           "No firmware of our own on the board.", size=11, fill=S.INK)

    S.section(30, 530, 520, 440, "SHEET INDEX")
    table(50, 570, [50, 420], [["#", "Sheet"]] + [[n, t] for n, _, t in SHEETS], size=11, row_h=22)

    S.section(570, 530, 520, 440, "POWER BUDGET (estimate)")
    table(590, 570, [220, 120, 140], [
        ["Load", "Typ. (W)", "Source"],
        ["MLKHN2601DM", "0.27", "Gen4-BPL brief"],
        ["AX88772C + int. PHY", "~0.45", "estimate (R-P1)"],
        ["LAN8720AI", "~0.15", "estimate"],
        ["USB2422", "~0.15", "estimate"],
        ["CP2102N, flash, EEPROM", "~0.05", "estimate"],
        ["LEDs (3)", "~0.03", ""],
        ["Buck loss (~10 %)", "~0.11", ""],
        ["Total", "~1.2", "≤ 2.5 W USB 2.0"],
    ], size=11, row_h=22)
    S.text(590, 790, "≈ 0.24 A from VBUS. Measure on the first boards; set the hub's", size=10, fill=S.MUTED)
    S.text(590, 805, "bMaxPower to the measured total + margin (R-U1).", size=10, fill=S.MUTED)

    S.section(1110, 530, 540, 440, "REVISIONS")
    table(1130, 570, [70, 100, 330], [
        ["Rev", "Date", "Change"],
        ["0.1", "2026-11-30", "v2.0 architecture sheet, assumptions A1–A8"],
        ["0.2", "2026-11-30", "checked against the Gen4-BPL brief"],
        ["0.3", "2026-11-30", "assumption review (docs/v2/REVIEW.md):"],
        ["", "", "PHY-to-PHY instead of Reverse-RMII (R-E1),"],
        ["", "", "≤100 mA child descriptors (R-U1),"],
        ["", "", "TVS 40 V (R-L1), buck for 4.4 V VBUS (R-P2),"],
        ["", "", "full 7-sheet set + BOM + netlist + ERC"],
    ], size=10, row_h=20)


# ============================================================================ main
def main():
    frame("2", "USB-C input, protection, 3.3 V", [
        "1. Whole board ≈ 1.0–1.4 W estimated (sheet 1) — inside the 2.5 W USB 2.0 budget.",
        "2. USB 2.0 allows ≤ 10 µF on VBUS at attach: C1 + C6 + D2 stay at ~10 µF nominal (less under DC bias).",
        "3. TLV62569 (2.5–5.5 V in, 100 % duty): +3V3 holds down to ~3.5 V VBUS. 17 V-rated fallback: TPS62162.",
        "4. USB-C sink only (5.1 kΩ on CC1/CC2), SBU unused. A USB-A plug variant drops R1/R2.",
        "5. SHELL → CHASSIS; CHASSIS → GND via R3 1 MΩ ∥ C5 4.7 nF. H1/H2 bond CHASSIS (sheet 7).",
        "6. F1 limits faults; FB1 keeps buck noise off the host's VBUS.",
    ], sheet_power)
    frame("3", "USB hub and management UART", [
        "1. Bus-powered hub: Linux budgets 100 mA per child (hub.c, USB 2.0 §7.2.1) and REJECTS a configuration",
        "   whose bMaxPower is higher. AX88772C EEPROM and CP2102N config must declare ≤ 100 mA (sheet 7, R-U1).",
        "2. Both ports non-removable (compound device): NON_REM straps R14/R15. The strap pins share functions",
        "   (LOCAL_PWR, SMBus): confirm values against USB2422 DS §2.5 at rev A. CFG_SEL straps = internal defaults.",
        "3. No port power switching: PRTPWR NC, OCS_N pulled up (on-board devices powered from +3V3).",
        "4. CP2102N-A02 (A01 is EOL). One-time config: max power ≤ 100 mA, GPIO.0 push-pull default high",
        "   (NESSUM_RST_N), GPIO.1 input (NESSUM_INT). The unit is found by USB topology, not by strings.",
        "5. R22/R23 0 Ω: remove to cut host access to the Nessum UART if the IC cannot lock its key (M1/M2).",
    ], sheet_hub)
    frame("4", "USB-Ethernet bridge and PHY-to-PHY link", [
        "1. CHANGED in rev 0.3: AX88772C uses its INTERNAL PHY. Reverse-RMII MAC-to-MAC does not work with the",
        "   in-kernel asix driver (6.1/6.6: ax88772_init_phy() needs a PHY on MDIO; carrier follows it) — R-E1.",
        "2. U11 LAN8720AI is the RMII PHY the MLKHN2601DM expects (brief block diagram: 'Ether PHY'). It also",
        "   sources the 50 MHz REF_CLK (nINTSEL=0, R53) and answers MDIO — resolves M9.",
        "3. PHY-to-PHY without magnetics: C42–C45 AC coupling, R40–R47 bias for current-mode drivers.",
        "   Validate eye/link on the eval set-up; for a voltage-mode PHY fit 0 Ω/DNP per its app note.",
        "4. Carrier in Linux = the on-board PHY link (up once both PHYs negotiate 100FD). Nessum link state:",
        "   still read over /dev/nessum-mgmt. U4 x16 (ORG high): MAC words 04h–06h (kernel reads them there).",
        "5. Y2 50 MHz oscillator + R56: DNP alternative REF_CLK source (only if the MLKHN must not take it from U11).",
    ], sheet_ethernet)
    frame("5", "Nessum IC and firmware flash", [
        "1. MLKHN2601DM pin names are FUNCTIONAL placeholders: the brief has no pinout (datasheet under NDA, M8).",
        "   Interfaces per the brief: RMII MAC, 3 UARTs, SPI flash I/F, JTAG, GPIO; single 3.3 V, on-chip DC-DC.",
        "2. RMII from U11 (sheet 4): U11 sources REF_CLK; U2 is the MAC and the MDIO master.",
        "3. UART0 = command interface to the host (assumed; which UART is M4). UART1 + JTAG → J4 debug pads.",
        "4. U10 holds the MegaChips firmware (2–4 MB). If the network key lands in U10 in clear, anyone who",
        "   reads U10 gets the common key — the key must live in OTP or be encrypted with an OTP key (M1).",
        "5. NESSUM_RST_N: R60/C62 power-on delay, driven by CP2102N GPIO.0 (sheet 3) and J3 pin 7.",
        "6. NESSUM_PHY_RST_N → R51 (DNP, sheet 4): lets the firmware reset U11 if it needs to.",
    ], sheet_nessum)
    frame("6", "Line interface", [
        "1. AFE coupling network (R90–R93, C90/C91) is a placeholder: values and topology from the MegaChips",
        "   reference design (M8). Line driver and 800 Ω RX termination are on-chip (brief).",
        "2. T1: 2–28 MHz signal transformer, ratio per reference design, ≥ 1.5 kVrms between windings.",
        "3. C3/C4 100 nF ≥ 100 V block 24 V DC and 50/60 Hz and must survive the D1 clamp (~65 V).",
        "4. D1 SMBJ40CA: 40 V standoff. 24 V AC +10 % peaks at 37.3 V, so a 36 V part would leak (R-L1).",
        "5. L4 CM choke (DNP, R94/R95 fitted) for EMC tuning; D3 3-electrode GDT (DNP) for outdoor runs.",
        "6. Use the ×1 channel (2–28 MHz). EN50561-1 (brief) covers in-home mains PLC; field wiring needs its own",
        "   EMC plan (CISPR 32 conducted on the line port) — R-L3.",
    ], sheet_line)
    frame("7", "Test, programming, mechanical, configuration", [
        "1. J3: program U10 in circuit with NESSUM_RST_N held low, or fit pre-programmed flash.",
        "2. J4 (DNP): MLKHN2601DM UART1 + JTAG for engineering units only. JTAG must be disabled/locked in",
        "   production if the IC supports it (key protection, M2).",
        "3. H1/H2 bond CHASSIS (USB shield, GDT) to the enclosure; H3/H4 NPTH.",
        "4. The configuration checklist is what the factory station must write and verify per unit.",
    ], sheet_test)
    frame("1", "Overview", [
        "1. 7 sheets generated from one model (hardware/v2/netlib.py): sheets, bom-v2.csv and netlist-v2.csv.",
        "2. ERC on every run: no single-connection nets, no unconnected parts, no duplicate designators.",
        "3. Pin numbers: connectors only. IC pin numbers come from each datasheet at rev A (MLKHN2601DM: NDA;",
        "   AX88772C: ASIX registration; USB2422, CP2102N, LAN8720A: public).",
        "4. Review of every assumption, with the fixes applied here: docs/v2/REVIEW.md.",
        "5. Not for layout until rev A (pin numbers, footprints, MegaChips reference design).",
    ], sheet_overview)
    errors = D.erc()
    if errors:
        print("ERC FAILED:\n  " + "\n  ".join(errors), file=sys.stderr)
        return 1
    D.write_bom(os.path.join(HERE, "bom-v2.csv"))
    D.write_netlist(os.path.join(HERE, "netlist-v2.csv"))
    print(f"ERC ok: {len(D.parts)} parts, {len(D.nets())} nets")
    return 0


if __name__ == "__main__":
    sys.exit(main())
