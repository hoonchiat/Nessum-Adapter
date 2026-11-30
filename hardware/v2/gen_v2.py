#!/usr/bin/env python3
"""Generate the v2.0 rev 0 schematic: option C with the MegaChips MLKHN2601DM.

    python3 hardware/v2/gen_v2.py

v2.0 keeps the option C architecture (USB2422 hub + AX88772C + CP2102N, no
microcontroller) and replaces the Socionext SC1320A with the MegaChips MLKHN2601DM
(Gen4-BPL Nessum, IEEE 1901-2020, Multihop, 800-ohm RX for daisy-chain wiring).
Interfaces, supply, memory, clock and package follow the MegaChips Gen4-BPL product
brief (docs/v2/SPECIFICATION.md §2). There is no public pinout yet, so pin names stay
functional and no pin numbers are shown.

Writes hardware/v2/schematic-v2.svg. Reuses hardware/gen_options.py.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import gen_options  # noqa: E402
from schlib import MUTED, box, text  # noqa: E402

MLKHN2601DM = {
    "short": "MLKHN2601DM",
    "name": "MLKHN2601DM",   # MegaChips; the full name collides with the +3V3 symbol
    "pin_note": "RMII + UART (brief); pins TBD",
    "supply": "MLKHN2601DM: single +3V3 (on-chip DC-DC)",
    "xtal": "31.25 MHz",
}

NOTES = [
    "1. Rev 0 = architecture schematic: every part and net, no pin numbers.",
    "2. v2.0 = option C with the MegaChips MLKHN2601DM instead of the SC1320A.",
    "3. Per the Gen4-BPL brief: RMII MAC, UART, single 3.3 V, QFN64. Pinout pending.",
    "4. Reverse-RMII: AX88772C is the PHY side; MAC-to-MAC w/o MDIO to confirm (M9).",
    "5. U10 serial flash (2-4 MB) holds the IC firmware. Line driver is on-chip (no U6).",
    "6. MAC in U4 (93C56/66): no write-protect pin → root can change it.",
    "7. Host reaches the MLKHN2601DM UART: the IC must lock the key itself (M1/M2).",
    "8. R22/R23 (0Ω): remove to cut host access to the UART if it cannot lock.",
]


def extras(u1, u2):
    # Variant choice, under U2's pin note.
    text(860, 862, "Multihop · RX 800 Ω (daisy chain) · band x1",
         size=10, anchor="middle", fill="#b3261e")
    # Parts the brief adds, in the free space right of U2.
    box(975, 772, 125, 82, "DC-DC (on-chip)", ["1.8 V / 0.9 V", "external L/C per", "datasheet"])
    box(975, 864, 125, 82, "U10 SPI flash", ["serial NOR 2-4 MB", "IC firmware", "on U2 SPI flash I/F"])
    text(1037, 960, "see docs/v2 §2", size=9, anchor="middle", fill=MUTED)


if __name__ == "__main__":
    gen_options.sheet(
        "C", nessum=MLKHN2601DM,
        title="USB 2.0 to Nessum adapter v2.0 (hub + AX88772C + CP2102N + MegaChips MLKHN2601DM)",
        heading="v2.0 — hub + AX88772C + CP2102N + MLKHN2601DM (rev 0)",
        subheading="Host: TI AM62x (eth2) · no MCU · assumptions: docs/v2/SPECIFICATION.md",
        notes=NOTES, extras=extras, out=os.path.join(HERE, "schematic-v2.svg"),
        generator="v2/gen_v2.py", date="2026-11-30")
