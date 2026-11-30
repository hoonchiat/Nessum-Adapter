#!/usr/bin/env python3
"""Generate the v2.0 rev 0 schematic: option C with the MegaChips MLKHN2601DM.

    python3 hardware/v2/gen_v2.py

v2.0 keeps the option C architecture (USB2422 hub + AX88772C + CP2102N, no
microcontroller) and replaces the Socionext SC1320A with the MegaChips MLKHN2601DM
(4th-generation Nessum, IEEE 1901-2020). The MLKHN2601DM datasheet has not been
read yet, so everything about its pins, rails and memory is an ASSUMPTION, tracked
in docs/v2/SPECIFICATION.md §3 (A1-A8). Dashed parts are footprints that are only
fitted if the datasheet needs them.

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
    "pin_note": "RMII + UART ASSUMED (A1); pins TBD",
    "supply": "MLKHN2601DM: +3V3 + core rail TBD (U9)",
}

NOTES = [
    "1. Rev 0 = architecture schematic: every part and net, no pin numbers.",
    "2. v2.0 = option C with the MegaChips MLKHN2601DM instead of the SC1320A.",
    "3. ASSUMED (A1): MLKHN2601DM has an RMII MAC + a UART host port. Confirm first.",
    "4. Reverse-RMII: AX88772C is the PHY side, so RMII nets connect by name.",
    "5. Dashed parts are TBD footprints, fitted only if the datasheet needs them.",
    "6. MAC in U4 (93C56/66): no write-protect pin → root can change it.",
    "7. Host reaches the MLKHN2601DM UART: the IC must lock the key itself (M1/M2).",
    "8. R22/R23 (0Ω): remove to cut host access to the UART if it cannot lock.",
]


def extras(u1, u2):
    # Variant choice, under U2's pin note.
    text(860, 862, "Multihop (A6) · RX 200/800 Ω TBD (M3)",
         size=10, anchor="middle", fill="#b3261e")
    # TBD footprints in the free space right of U2.
    box(975, 772, 125, 82, "U9 core LDO", ["+3V3 → core rail", "if needed (A4)", "DNP until datasheet"],
        dashed=True)
    box(975, 864, 125, 82, "U10 ext. memory", ["SPI flash / SDRAM", "if needed (A5)", "DNP until datasheet"],
        dashed=True)
    text(1037, 960, "see docs/v2 §3", size=9, anchor="middle", fill=MUTED)


if __name__ == "__main__":
    gen_options.sheet(
        "C", nessum=MLKHN2601DM,
        title="USB 2.0 to Nessum adapter v2.0 (hub + AX88772C + CP2102N + MegaChips MLKHN2601DM)",
        heading="v2.0 — hub + AX88772C + CP2102N + MLKHN2601DM (rev 0)",
        subheading="Host: TI AM62x (eth2) · no MCU · assumptions: docs/v2/SPECIFICATION.md",
        notes=NOTES, extras=extras, out=os.path.join(HERE, "schematic-v2.svg"),
        generator="v2/gen_v2.py", date="2026-11-30")
