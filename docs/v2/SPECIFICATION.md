# USB 2.0 ↔ Nessum Adapter — v2.0 Specification (MegaChips MLKHN2601DM)

**Document status:** Draft v2.0-0.1, 2026-11-30
**Based on:** [v1 specification](../SPECIFICATION.md) (Draft v0.6, option C)

> **Not yet checked against the MLKHN2601DM datasheet.** This design keeps v1's
> architecture and swaps the Nessum IC. Everything about the new IC's pins, rails,
> memory and security that the public material does not state is an **assumption**
> (§3, A1–A8) or an **open question for MegaChips** (§4, M1–M8). Confirm **A1 first**:
> it decides whether the architecture carries over at all.

---

## 1. What changes from v1

v2.0 is **option C with the MegaChips MLKHN2601DM in place of the Socionext SC1320A**.
Option C is a USB2422 hub plus an ASIX AX88772C and a Silicon Labs CP2102N, with no
microcontroller and no firmware.

| Area | v1 | v2.0 |
|---|---|---|
| Nessum IC | Socionext SC1320A | **MegaChips MLKHN2601DM** (4th generation, IEEE 1901-2020) |
| IC variant | — | **Multihop** recommended (A6); RX impedance **200 Ω or 800 Ω: open** (M3) |
| Supply rails | single +3V3 | +3V3, plus a **core-rail LDO footprint U9** (DNP until the datasheet, A4) |
| External memory | none | **footprint U10** (DNP until the datasheet, A5) |
| Who must lock the network key | the SC1320A (v1 S1–S2) | the **MLKHN2601DM** (M1–M2): still the go/no-go for option C |
| Nessum command set (factory key, link status) | SC1320A, from Socionext (v1 S4) | MLKHN2601DM, from MegaChips (M4) |
| Factory tool | `--backend c` | `--backend c --hw v2` (**v2 is now the default**; v1 boards use `--hw v1`) |

**Unchanged**, provided A1 holds:
- **Linux host side:** `asix` → `eth2`, `cp210x` → `/dev/nessum-mgmt`, the udev rules
  and the network config ([v1 §7–8](../SPECIFICATION.md#7-usb-device-definition)).
- **USB topology and IDs:** the hub, AX88772C and CP2102N with the vendors' default
  VID:PIDs and our product strings.
- **MAC handling:** in the AX88772C EEPROM, programmed per production run, and not
  hardware-lockable (v1's accepted trade-off).
- **Line interface concept:** functional isolation, DC blocking and TVS
  ([v1 §6](../SPECIFICATION.md#6-line-interface--safety)).
- **Factory procedures:** run/block/quantity logging, labelling only after VERIFIED,
  and labels with QR codes.

## 2. The MLKHN2601DM: what is known

Only these facts are from public MegaChips/Nessum material (search results; the
product brief itself has not been read yet):

- MegaChips' **4th-generation Nessum ("Gen4 BPL")** chip, built to **IEEE 1901-2020**,
  IEEE 1901b and IEEE 1901c. That is the same generation as v1's SC1320A.
- Two **receive-impedance variants: 200 Ω and 800 Ω**.
- Two **network variants:** **Multi-hop**, and **Streamer ("Complete")**, aimed at
  high-speed applications.

Sources: [Nessum Alliance chipset page](https://nessum.org/products/chipsets/mcc-gen4-bpl) ·
[MegaChips Gen4 BPL product brief (PDF)](https://hd-plc.megachips.com/wp-content/uploads/2022/02/Megachips-Gen4-BPL_Product-Brief_230122.pdf).

**Not known yet:**
- the host interfaces;
- supply rails and power consumption;
- package and size;
- internal memory;
- whether the line driver is integrated;
- the crystal;
- the security features: key storage and locking;
- price and availability.

## 3. Assumptions register

Each line says what v2.0 assumes, where it shows in the design, and what changes if it
is wrong. The schematic marks them by number.

| # | Assumption | In the design | If wrong |
|---|---|---|---|
| **A1** | **The MLKHN2601DM has an RMII MAC host port for data and a UART for commands** (as the MegaChips MLKHN150x and the SC1320A do). | Reverse-RMII to the AX88772C; CP2102N on the UART | **MII:** the AX88772C's Reverse-MII mode may work (check its datasheet). **RGMII/SGMII only:** replace the AX88772C with a USB bridge that has an RGMII port (e.g. Microchip LAN7801, in-kernel `lan78xx` driver; MAC-to-MAC operation without a PHY to be confirmed); review the hub and the host config. **SPI data only:** option C no longer works, so fall back to option A (RT1062 MCU). |
| A2 | The UART uses 3.3 V logic and needs no flow control beyond RX/TX. | CP2102N TXD/RXD via R22/R23; GPIO0 → reset, GPIO1 ← interrupt | Level shifter, or wire RTS/CTS (the CP2102N has them) |
| A3 | Power stays well inside the USB 2.0 budget (2.5 W). | Bus-powered, U5 buck ≥ 1 A | Raise U5. Above ~1.5 W in total, plan for external power. |
| A4 | 3.3 V I/O, possibly plus one core rail. | U9 LDO footprint, DNP | More rails: add regulators, re-do the power section |
| A5 | Program/packet memory is integrated, as on the MLKHN150x (128 Mb SDRAM on-die). | U10 footprint (SPI flash / SDRAM), DNP | Fit U10. External SDRAM means more layers and length matching. |
| A6 | **Multihop variant**: long RS-485 runs and 24 V building wiring with several nodes need relaying. | BOM note | Streamer only for point-to-point, high-speed links |
| A7 | The line driver is integrated, or a reference-design part is named. | U6 footprint (0–1) | Fit U6 per the reference design |
| A8 | The IC can source or accept the 50 MHz RMII reference clock; Y3 is its own crystal. | Y2 DNP option, Y3 | Fit Y2 |

**Package:** unknown. A fine-pitch BGA (like the MLKHN150x's 238-ball LBGA) means at
least a 4-layer board with via-in-pad or 6 layers, plus X-ray inspection. A QFN keeps
v1's 4-layer board.

## 4. Questions for MegaChips

| # | Question | Impact |
|---|---|---|
| **M1** | **Blocking.** Can the MLKHN2601DM store the network key in its own non-volatile storage, so that it cannot be read back over the UART, the RMII side, or by probing external memory? | Option C viability. "No" means option A. |
| **M2** | **Blocking.** Can key read-back and key changes be permanently disabled after factory programming? | Option C viability. "No" means option A, or cutting R22/R23 after programming (no in-field status). |
| M3 | Which RX-impedance variant (200 Ω or 800 Ω) suits a 120 Ω RS-485 twisted pair and a 24 V AC/DC cable with loads? Does the choice change the coupling transformer (T1)? | Part number, T1, line-side layout |
| M4 | The UART (or other) command set for configuration, key loading, lock and link status: documented and licensed for our factory tools? | `Mlkhn2601Uart` in [`optionc.py`](../../host/tools/optionc.py) |
| M5 | Does the IC report Nessum link state (pin or command)? | In-field status over `/dev/nessum-mgmt` |
| M6 | Interoperability on one cable with Socionext SC1320A nodes (also IEEE 1901-2020) and with MLKHN150x (HD-PLC3) nodes. | Mixing v1 and v2 units; installed base |
| M7 | Price at our volume, distribution (DigiKey / MegaChips store), lead time, low-volume support, eval kit. | Go/no-go |
| M8 | Datasheet (NDA?), reference design (AFE, coupling, line driver), EMC data for 2–28 MHz on unshielded pairs. | Rev A schematic, compliance plan |

## 5. Datapath

```
Linux ─USB HS─► [USB2422 hub] ─┬─► [AX88772C] ─Reverse-RMII (A1)─► [MLKHN2601DM MAC] ─► Nessum PHY/AFE ─► medium
                               └─► [CP2102N]  ────UART (A1, A2)──► [MLKHN2601DM command interface]
```

Throughput: expected to stay limited by the line, not the USB or RMII side
([v1 §3.3](../SPECIFICATION.md#33-throughput-budget)). Check this against the
MLKHN2601DM's PHY rate once known. If the Streamer variant can exceed ~95 Mbit/s of
application throughput, the 100 Mbit/s RMII link becomes the ceiling.

## 6. Hardware

- **Schematic rev 0:** [`../../hardware/v2/schematic-v2.svg`](../../hardware/v2/schematic-v2.svg),
  generated by [`../../hardware/v2/gen_v2.py`](../../hardware/v2/gen_v2.py), which reuses
  the option C generator.
- **BOM:** [`../../hardware/v2/bom-v2.csv`](../../hardware/v2/bom-v2.csv). Changed from v1's
  option C: U2, U6, Y3 and T1 notes; new **U9** (core LDO, DNP) and **U10** (external
  memory, DNP).

![v2.0 schematic rev 0](../images/schematic-v2.png)

Dashed parts on the sheet are footprints, fitted only if the datasheet needs them.
MLKHN2601DM pin names are functional placeholders.

## 7. Host software and factory tooling

- **Linux:** no change if A1 holds (`asix`, `cp210x`, the same udev rules and `eth2`).
  If A1 fails toward RGMII, the bridge's driver changes (e.g. `lan78xx`), and the udev
  rule and the factory EEPROM backend change with it.
- **Factory tools:** `factory_program.py` and `factory_ui.py` take `--hw v1|v2`, with
  **v2 as the default**. With v2 the station drives the MLKHN2601DM through
  `Mlkhn2601Uart`. Until MegaChips provides the command set (M4), it stops with a clear
  message **before any MAC address is reserved**, exactly as v1 does for the SC1320A.
  The station header shows the hardware version.
- **Option A fallback (RT1062):** if M1/M2 rule out option C, the existing firmware
  carries over. Its Nessum layer (`firmware/platform/rt1062/plat_rt1062.c`) uses a
  placeholder line protocol either way. Implement the MegaChips commands there.

## 8. Power budget

TBD from the datasheet (A3). v1's budget applies to everything except U2, U9 and U10:
[v1 §5](../SPECIFICATION.md#5-power-budget-preliminary). For comparison, MegaChips'
previous generation (MLKHN1500AM) drew ~0.57 W active, which still fits.

## 9. Plan

1. **Get the datasheet and product brief** (NDA if required) and check **A1**. That is
   the go/no-go for keeping option C's datapath. Then go through A2–A8 and update
   `gen_v2.py`: pin names, rails, and fit or remove U9/U10/U6/Y2.
2. **Get answers to M1/M2** (key storage and lock), the go/no-go for option C, and **M3**
   (variant).
3. **Eval set-up:** a MegaChips Gen4 eval board (RMII exposed), an AX88772C board in
   Reverse-RMII mode, and a CP2102N on the IC's UART. Verify `asix` → `eth2` on the
   AM62x, `iperf3` across a Nessum link on a real RS-485 pair and on a 24 V cable, and
   interoperability with any v1 units (M6).
4. **Factory backend:** implement `Mlkhn2601Uart` from the M4 command set. Then make a
   first run with `--hw v2`.
5. **Schematic rev A** with real pin numbers, then layout, EMC pre-compliance, and
   key-lock verification from the host (attempt read-back and change).
