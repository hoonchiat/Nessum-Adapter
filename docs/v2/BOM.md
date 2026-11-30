# v2.0 Bill of Materials (rev 0.8)

**Date:** 2026-11-30 · **Applies to:** v2.0 rev 0.8 ([schematic set](../../hardware/v2/sheets/),
[spec](SPECIFICATION.md))

Both BOM files are generated with the schematics by
[`hardware/v2/gen_board.py`](../../hardware/v2/gen_board.py), so they always match the
sheets:

| File | Content |
|---|---|
| [`bom-v2.csv`](../../hardware/v2/bom-v2.csv) | Assembly BOM: one line per value, package and function, with fitted/DNP, manufacturer, MPN, alternate and status |
| [`bom-v2-purchase.csv`](../../hardware/v2/bom-v2-purchase.csv) | Purchasing BOM: one line per MPN, fitted parts only, quantity per board. Copper features are left out; TBD lines come last. |

**Generation fails** if any part has no sourcing entry. Every part needs an MPN or an
explicit TBD or PCB status, the same way every IC needs a temperature grade (R-T1).

## Status column

| Status | Meaning | Fitted parts |
|---|---|---|
| `ref-design` | Named in the vendor datasheet or reference design this circuit follows (TLV62569 typical application, LM5180 Design 1) | 18 |
| `verified` | MPN and key ratings (value, voltage, temperature) seen in a distributor listing during this review | 10 |
| `catalog` | Standard catalogue MPN (Murata GRM, Yageo RC, Littelfuse, Microchip, …); confirm stock and the reel suffix | 128 |
| `verify` | Ordering code built from the series' code system; confirm with the distributor before ordering | 1 (Y1) |
| `TBD` | Value depends on data we don't have yet: the MLKHN2601DM datasheet and reference design (M8) | 12 |
| `PCB` | Copper feature, nothing to buy: test points, fiducials, mounting holes, J3 pads | 21 |

Every chosen part meets **−40…+70 °C**. Most are rated −40…+85 °C or wider; the
connectors and passives have their range in the package column. The generator checks
the IC grades (R-T1).

## Choices worth knowing

| Ref | MPN | Why |
|---|---|---|
| U1 | Microchip LAN9500AI-ABZJ | Industrial −40…+85 °C; in-kernel `smsc95xx` (R-T1) |
| Y1 | ECS-2520MV-250-CN-TR (25 MHz, ±25 ppm, −40…+85 °C) | **New in rev 0.8.** The LAN9500Ai takes a 0–3.3 V oscillator on XI (DS §8.7; XO open, R35 22 Ω series). This avoids the crystal's drive-level, CL and ppm-budget questions at −40 °C. **Status `verify`:** the ±25 ppm `-CN` grade is listed for 50 MHz; confirm the 25 MHz code. |
| Y2 | ECS-2520MV-500-CN-TR | 50 MHz, ±25 ppm, −40…+85 °C: margin on RMII's ±50 ppm |
| Y4 | ECS-240-12-33Q-JES-TR | 24 MHz, 12 pF, −40…+125 °C; the USB2422 allows ±350 ppm, and its 18 pF load caps stay |
| L1 | Coilcraft XAL4020-222ME | The TLV62569 datasheet's inductor. It is 4 × 4 mm, not the 2520 drawn before. |
| U12 parts | LM5180 Design 1 BOM | Every part comes from TI's table: Würth 750317605 (T2), DFLZ24-7, CMDD4448, FSV340FP, BZX585-C5V6, the Murata 1210 X7S capacitors |
| C80 | Panasonic EEE-FK1J221AQ | 220 µF 63 V, −55…+105 °C, 0.8 A ripple, AEC-Q200. A standard electrolytic in place of the hybrid polymer, which has no 63 V / 220 µF part in this size. |
| F2 | Littelfuse 1812L050/60MR | 0.5 A hold, 60 V, −40…+85 °C |
| L5, L6 | Bourns SRR1260-101M | 100 µH, 1.7 A saturation, −40…+125 °C |
| L4, L7 | Würth Elektronik 744227 | 2 × 51 µH, 1 A, 80 V, −40…+125 °C, AEC-Q200. **L4:** check against the MegaChips coupling design (R-L2). |
| J1 | JAE DX07S016JA3R1500 | USB-C 16-pin USB 2.0 receptacle, −40…+85 °C. Alternate: Same Sky UJ20-C-H-G-SMT-3A-P16-TR. |
| J2, J5 | Phoenix Contact 1757242 + plug 1757019 | MSTB 2,5 5.08 mm pluggable, −40…+100 °C. **Order the plug with each board.** |

## Open items

1. **TBD (12 fitted parts), all waiting for the MegaChips datasheet and reference design (M8):**
   - Y3 (31.25 MHz) and its load capacitors C60/C61;
   - L2/L3 (DC-DC inductors);
   - T1 (line transformer);
   - the coupling network C90/C91 and R90–R93.
2. **To confirm before ordering:**
   - the Y1 ordering code (`verify`);
   - the DNP Y2 safety capacitor C85 (Murata GA342QR7GF102KW01L, `verify`);
   - the DNP GDT D3 (TBD: a 90 V 3-electrode SMD part, e.g. Bourns 2036 series).
3. **Second sources:** alternates are listed where one was checked. The Murata/Yageo
   passives have many drop-in equivalents; the active parts are single-source.
4. **Lifecycle:** check W25Q32JVSSIQ availability (R-N8 note in the review).

## Sources

- [ECS-2520MV-500-BN-TR](https://www.digikey.ca/en/products/detail/ecs-inc/ECS-2520MV-500-BN-TR/8593637) and [ECS-2520MV-500-CN-TR](https://www.digikey.co.uk/en/products/detail/ecs-inc/ECS-2520MV-500-CN-TR/8593615)
- [ECS-240-12-33Q-JES-TR](https://www.digikey.com/en/products/detail/ecs-inc/ECS-240-12-33Q-JES-TR/6050963)
- [Littelfuse 1812L050/60](https://www.littelfuse.com/products/fuses-overcurrent-protection/polyswitch-resettable-pptc-devices/surface-mount-polyswitch-resettable-pptc-devices/1812l/1812l050-60)
- [Panasonic EEE-FK1J221AQ](https://www.digikey.co.uk/en/products/detail/panasonic-industry/EEE-FK1J221AQ/1879884)
- [Bourns SRR1260-101M](https://www.digikey.ca/en/products/detail/bourns-inc/SRR1260-101M/2127403)
- [Würth 744227](https://uk.farnell.com/wurth-elektronik/744227/line-filter-smd-common-mode-2x51uh/dp/1636267)
- [JAE DX07S016JA3R1500](https://www.digikey.com/en/products/detail/jae-electronics/DX07S016JA3R1500/12354006)
- [Same Sky UJ20 series](https://www.mouser.in/new/same-sky/cui-uj20-usb2-receptacle/)
- [LAN9500AI-ABZJ](https://www.digikey.com/en/products/detail/microchip-technology/LAN9500AI-ABZJ/3872139)
- TI TLV62569 SLVSDG1C (typical application BOM) and TI LM5180 SNVSB06D (Design 1, Table 2), as downloaded for the pin review.
