# USB 2.0 ↔ Nessum Adapter — v2.0 Specification (MegaChips MLKHN2601DM)

**Document status:** Draft v2.0-0.8, 2026-11-30 (Gen4-BPL brief + [assumption review](REVIEW.md) + component datasheets)
**Based on:** [v1 specification](../SPECIFICATION.md) (Draft v0.6, option C)

> **Checked against MegaChips' public Gen4-BPL product brief, not the full datasheet.**
> The brief confirms the architecture (RMII MAC + UART, single 3.3 V, QFN64). It has no
> pinout and no electrical tables, which presumably come with the datasheet from MegaChips
> under NDA. Its pin names on the schematic stay functional until then. The key-lock
> question (M1/M2) is still the go/no-go for this no-microcontroller design.
>
> **Rev 0.3 fixes two problems** found by the [assumption review](REVIEW.md):
> - **Ethernet link:** the AX88772C now uses its internal PHY, linked PHY-to-PHY to a
>   LAN8720AI RMII PHY in front of the MLKHN2601DM. The in-kernel `asix` driver needs a
>   real PHY, so Reverse-RMII cannot work (R-E1).
> - **USB power:** both devices behind the bus-powered hub must declare ≤ 100 mA (R-U1).
>
> **Rev 0.4 adds datasheet pin numbers** to every IC except the MLKHN2601DM, and fixes
> what the datasheets contradicted ([review](REVIEW.md#what-changed-in-rev-04)):
> - LAN8720A REF_CLK In mode with a 50 MHz oscillator (REF_CLK Out is not RMII-compliant, R-E6);
> - the AX88772C pinout and EEPROM map (R-E7, R-E5);
> - the USB2422 straps (R-U6) and the CP2102N hook-up (R-U7).
>
> The USB2422 reports self-powered, so the ≤ 100 mA rule above is no longer needed;
> what remains is a compliance gap (R-U1).
>
> **Rev 0.5: powered from an external 24 V AC or DC supply** (J5, either polarity). An
> isolated LM5180 flyback makes +5V, so the field side stays isolated from the host's USB
> ground. USB VBUS is only sensed. The board is now truly self-powered, which closes
> R-U1 (§8, [review](REVIEW.md#what-changed-in-rev-05)).
>
> **Rev 0.6: UL 60730-1 / CE review** ([COMPLIANCE.md](COMPLIANCE.md)). Electrical safety is
> low risk: everything is SELV, Class III. The high risks are the PLC line port's
> conducted emissions under the EMC Directive, since no harmonised standard covers PLC on
> non-mains wiring (C-E1), and the EU Cyber Resilience Act, which needs a field firmware
> update path (M10) and key protection (M1/M2). Fixed in the design: SMCJ40CA input TVS,
> L7 CM choke on J5, L4 line CM choke fitted, USB2422-I; SELV/Class 2 supply.
>
> **Rev 0.7: −40…+70 °C ambient.** The AX88772CLF is a 0…70 °C part only (DS V1.31 §8), so
> the USB-Ethernet bridge is now the **Microchip LAN9500Ai** (−40…+85 °C, in-kernel
> `smsc95xx`, 0424:9e00). Every IC is now rated −40…+85 °C or wider, checked on every
> generation. Passives are specified for the range: X7R/X7S instead of X5R, a hybrid-polymer
> bulk capacitor, and −40 °C crystals, oscillator and connectors ([review](REVIEW.md) R-T1).

---

## 1. What changes from v1

v2.0 is **option C with the MegaChips MLKHN2601DM in place of the Socionext SC1320A**.
Option C is a USB2422 hub plus a USB-Ethernet bridge and a Silicon Labs CP2102N, with no
microcontroller and no firmware of our own. v1 uses the ASIX AX88772C; v2.0 uses the
Microchip LAN9500Ai since rev 0.7 (−40…+70 °C). Since rev 0.3 the bridge reaches the
Nessum IC through its own PHY and a LAN8720AI RMII PHY, instead of Reverse-RMII.

| Area | v1 | v2.0 |
|---|---|---|
| Nessum IC | Socionext SC1320A | **MegaChips MLKHN2601DM**: Gen4-BPL, IEEE 1901-2020, **Multihop**, **800 Ω RX** (daisy chain) |
| USB-Ethernet bridge | ASIX AX88772C (0…70 °C), `asix` | **Microchip LAN9500Ai** (−40…+85 °C), `smsc95xx` (R-T1) |
| Bridge ↔ Nessum IC | AX88772C Reverse-RMII, MAC-to-MAC | **LAN9500Ai internal PHY ↔ PHY-to-PHY (AC-coupled) ↔ U11 LAN8720AI ↔ RMII** (R-E1) |
| Operating temperature | not specified | **−40…+70 °C ambient**; every IC rated ≥ −40…+85 °C (R-T1) |
| `eth2` carrier | "always up" (in fact never up, R-E1) | follows the on-board PHY link: up when powered |
| Board power | USB VBUS (bus-powered) | **external 24 V AC or DC** (J5, either polarity) → isolated LM5180 flyback → +5V → +3V3; USB VBUS sensed only (R-P4) |
| USB power descriptors | not specified | **self-powered**, and now true: the hub, LAN9500Ai (PWR_SEL strap) and CP2102N all report self-powered (R-U1 closed) |
| RMII REF_CLK | — | **Y2 50 MHz oscillator** → U11 CLKIN and U2 REF_CLK (REF_CLK In mode, R-E6) |
| Line TVS | 36–40 V standoff | **40 V** (SMBJ40CA; 24 V AC +10 % peaks at 37.3 V, R-L1) |
| Package | 7×7 mm QFN | **QFN64**: 4-layer board as before |
| Supply | single +3V3 | **single +3V3**; the 1.8 V / 0.9 V core rails come from **on-chip DC-DC** (external L/C per datasheet) |
| External memory | none | **U10: SPI NOR serial flash, 2–4 MB**, for the IC's firmware |
| Line driver | external U6 "if required" | **integrated**: U6 removed |
| Nessum IC clock | per datasheet | **31.25 MHz** (Y3) |
| Who must lock the network key | the SC1320A (v1 S1–S2) | the **MLKHN2601DM** (M1–M2), still the go/no-go for option C |
| Nessum command set (factory key, link status) | SC1320A, from Socionext (v1 S4) | MLKHN2601DM, from MegaChips (M4) |
| Factory tool | `--backend c` | `--backend c --hw v2` (**v2 is the default**; v1 boards use `--hw v1`) |

**Unchanged in principle:**
- **Linux host side:** bridge driver → `eth2` (`smsc95xx` on v2.0, `asix` on v1),
  `cp210x` → `/dev/nessum-mgmt`, the udev rules (they match both bridges) and the network
  config ([v1 §7–8](../SPECIFICATION.md#7-usb-device-definition)).
- **USB topology and IDs:** the hub, bridge and CP2102N with the vendors' default VID:PIDs
  (LAN9500Ai 0424:9e00).
- **MAC handling:** in the bridge's EEPROM (LAN9500Ai: bytes 01h–06h), programmed per
  production run, and not hardware-lockable (v1's accepted trade-off).
- **Line interface concept:** functional isolation, DC blocking and TVS
  ([v1 §6](../SPECIFICATION.md#6-line-interface--safety)).
- **Factory procedures:** run/block/quantity logging, labelling only after VERIFIED,
  and labels with QR codes.

## 2. The MLKHN2601DM: facts from the product brief

Source: [MegaChips Gen4-BPL product brief (PDF)](https://hd-plc.megachips.com/wp-content/uploads/2022/02/Megachips-Gen4-BPL_Product-Brief_230122.pdf)
and the [Nessum Alliance chipset page](https://nessum.org/products/chipsets/mcc-gen4-bpl).

| Item | From the brief |
|---|---|
| Standard | IEEE 1901-2020 (PHY/MAC), ITU-T G.9905 (Multihop routing). The Nessum page adds IEEE 1901b / 1901c. |
| Integration | "PHY, MAC, AFE including high precision A/D, D/A data converters, programmable gain amplifier (PGA), bandpass filter, DC-DC converters, and line driver in a single compact package" |
| CPU | 32-bit **RISC-V**, 125 MHz system clock, I/D cache. Runs FreeRTOS with an "Ethernet & Serial Bridge" stack (an IP stack is optional). |
| Host / peripheral interfaces | **RMII / Ethernet MAC** (the block diagram shows it going to an "Ether PHY"), **UART ×3**, **SPI host I/F**, I2S, IrDA, I2C, PWM, PDM, Manchester, JTAG, GPIO (24 DIO) |
| Memory | **external serial flash, 2–4 MB**, on the SPI flash interface |
| Security blocks | **AES-128** (AES-GCM block), **OTP**, CRC, watchdog |
| Supply | **3.3 V** single supply; on-chip DC-DC for 1.8 V / 0.9 V; on-chip POR and PLL |
| Clock | **31.25 MHz** |
| Power | **0.27 W** typical |
| Package / temperature | **QFN64**, **−40 to +85 °C** |
| Modulation / FEC | Wavelet OFDM; RS/CC, LDPC |
| Media | "any type of wiring (AC or DC power lines, coaxial cables, twisted-pair, phone lines, etc.)" |
| EMC | "Meets EN50561-1 EMC requirements" |
| Dev resources | Gen4-BPL EVK with power control, channel monitoring, net test and a Network Manager |

**Channels** (selectable band ↔ PHY rate):

| Channel | Band (MHz) | PHY rate (Mbit/s) |
|---|---|---|
| ×2 | 4–56 | 500 |
| **×1** | **2–28** | **240** |
| ×1/2 | 1–14 | 120 |
| ×1/4 | 0.5–7 | 60 |
| ×1/8 | 0.25–3.5 | 30 |
| ×1/16 | 0.13–1.8 | 15 |
| ×1/32 | 0.06–0.88 | 7.5 |

**Variants:**

| Part | Version | RX impedance | Brief's guidance |
|---|---|---|---|
| MLKHN2500DM | Streamer | 200 Ω | Streamer: up to 500 Mbit/s PHY, 128 nodes, single-hop mesh, TDM + CSMA/CA |
| MLKHN2600DM | Streamer | 800 Ω | |
| MLKHN2501DM | **Multihop** | 200 Ω | "200-Ohm version for **Free Topology** networks" |
| **MLKHN2601DM** | **Multihop** | **800 Ω** | "800-Ohm RX impedance … mainly used in **daisy chain** networks" |

Multihop: up to 320 Mbit/s PHY, **1024 nodes**, 10-hop mesh/repeater (CMSR, ITU-T
G.9905), CSMA/CA, "extending range up to 10x".

**Inconsistency to clear with MegaChips:** the Nessum page describes the 2501DM as
"Multi-hop or Streamer: Long range" and the 2601DM as "Multi-hop or Streamer: High
Speed". The brief lists both simply as Multihop. This spec follows the brief.

**Not in the brief:**
- the pinout and pin functions;
- I/O voltage levels;
- the DC-DC external parts;
- whether the RMII port can source the 50 MHz REF_CLK, and whether it needs MDIO;
- the UART command set;
- where and how the network key is stored and locked;
- secure boot;
- price and availability.

## 3. Variant choice

**MLKHN2601DM (Multihop, 800 Ω) is right for the RS-485 twisted pair.** RS-485 wiring
is a daisy chain (bus with short stubs), which is exactly what MegaChips recommends the
800 Ω variant for. Multihop also covers long runs and many nodes (up to 1024, 10 hops).

**24 V AC/DC cables are often wired as a free topology** (stars and branches to each
load). For those installations, MegaChips recommends the 200 Ω variant,
**MLKHN2501DM**. If the 24 V installed base is mostly free topology:
- build a second BOM variant with the 2501DM (same QFN64 package; confirm it is
  pin-compatible, M3);
- **do not mix** 200 Ω and 800 Ω nodes on one cable until MegaChips confirms that this
  works.

**Band:** use the **×1 channel (2–28 MHz)**, as v1 planned, or narrower on noisy lines.
The ×2 channel (4–56 MHz) needs a new EMC assessment for unshielded field wiring and is
not planned.

## 4. Assumptions register

| # | Assumption | Status after the brief | In the design |
|---|---|---|---|
| **A1** | RMII MAC for data + UART for commands | **Confirmed** (RMII/Ethernet MAC, UART ×3). The brief shows the MAC driving an Ethernet PHY. | **Rev 0.3:** RMII to U11 LAN8720AI (PHY-to-PHY to the AX88772C); CP2102N on a UART |
| A2 | UART at 3.3 V logic, RX/TX only | Likely (3.3 V supply); I/O levels not stated | CP2102N via R22/R23 |
| A3 | Power well inside the USB 2.0 budget | **Confirmed**: 0.27 W typical. Since rev 0.5 the board runs from 24 V, not USB | U5 buck ≥ 1 A (ample), fed by U12 |
| A4 | Possible second rail | **Resolved: single 3.3 V**, on-chip DC-DC | U9 removed; DC-DC L/C per datasheet |
| A5 | Memory integrated | **Wrong: needs 2–4 MB external SPI flash** | **U10 fitted** |
| A6 | Multihop variant | **Confirmed by the brief's guidance** for daisy-chain RS-485 (§3) | U2 = MLKHN2601DM |
| A7 | Line driver integrated or named | **Resolved: integrated** | U6 removed |
| A8 | REF_CLK and crystal | Crystal **31.25 MHz**. REF_CLK: **Y2 50 MHz oscillator** (rev 0.4; U11 REF_CLK Out is not RMII-compliant, R-E6) | Y3 31.25 MHz; Y2 fitted |

## 5. Questions for MegaChips

| # | Question | Impact |
|---|---|---|
| **M1** | **Blocking.** Where is the network key stored? The chip has **OTP** and AES-GCM, but its firmware and configuration live in the **external SPI flash (U10)**. If the key is in U10 in clear, anyone who reads the flash chip gets the common key. Is it in OTP, or encrypted with an OTP-held key? | Option C viability. "No" means option A (RT1062). |
| **M2** | **Blocking.** Can key read-back and key changes over the UART (and the RMII side) be permanently disabled after factory programming? Is there secure boot, so a reflashed U10 cannot bypass the lock? | Option C viability. Fallback: option A, or cut R22/R23 after programming. |
| M3 | Confirm the variant: 800 Ω for daisy-chained RS-485 and 200 Ω for free-topology 24 V wiring. Are the 2601DM and 2501DM pin-compatible? Can 200 Ω and 800 Ω nodes share a cable? Resolve the Nessum page / brief inconsistency. Is a different T1 needed per variant? | BOM variants, T1 |
| M4 | The UART command set (or the "Ethernet & Serial Bridge" management interface) for configuration, key loading, lock and link status: documented and licensed for our factory tools? Which of the 3 UARTs? | `Mlkhn2601Uart` in [`optionc.py`](../../host/tools/optionc.py) |
| M5 | Link-state reporting (pin or command) | In-field status over `/dev/nessum-mgmt` |
| M6 | Interoperability with Socionext SC1320A nodes (also IEEE 1901-2020) and with MLKHN150x (HD-PLC3) nodes | Mixing v1 and v2 units |
| M7 | Price at our volume, distribution, lead time, low-volume support, EVK | Go/no-go |
| M8 | Full datasheet (pinout, I/O levels, DC-DC parts), reference design (coupling, T1), approved SPI flash list | Rev A schematic |
| **M10** | How is the firmware in U10 updated in the field: over UART or Ethernet, authenticated? Band notching and TX-power control? Has any reference design passed EN 55032 on non-mains wiring? | EU CRA security updates (C-Y2); CE line-port emissions (C-E1) |
| ~~M9~~ | ~~MAC-to-MAC RMII without a PHY~~ **Designed out in rev 0.3:** U11 LAN8720AI is a real RMII PHY (MDIO; REF_CLK from Y2 since rev 0.4). Still worth asking which PHYs the MegaChips firmware supports. | Confirm LAN8720A support |

## 6. Datapath

```
Linux ─USB HS─► [USB2422 hub] ─┬─► [LAN9500Ai + PHY] ═PHY-to-PHY═ [LAN8720AI] ─RMII+MDIO─► [MLKHN2601DM] ─► AFE + line driver ─► medium
                               └─► [CP2102N] ──────────────UART + RST/INT──────────────► [MLKHN2601DM]
                                                                                        [U10 SPI flash 2–4 MB: IC firmware]
```

The PHY-to-PHY link is on the board: 100BASE-TX between two PHYs, AC-coupled without
magnetics (C42–C45, bias R40–R47). Validate the link margin on the eval set-up (R-E3).

**Throughput:** Multihop reaches up to 320 Mbit/s PHY (240 Mbit/s on the ×1 2–28 MHz
channel). On good lines the **100 Mbit/s RMII link can become the ceiling**; on long or
noisy RS-485 and 24 V runs the line still dominates. The bridge is 100 Mbit/s too
(LAN9500Ai). If measured throughput sits at the RMII limit, a gigabit bridge
with an RGMII port is a later option, but only if the MLKHN2601DM's MAC supports RGMII,
which the brief does not show.

## 7. Hardware

**Schematic set rev 0.8** (9 sheets), generated with BOM, netlist and pin table from one
model by [`../../hardware/v2/gen_board.py`](../../hardware/v2/gen_board.py). An
electrical-rule check runs on every generation. It includes pin coverage (every pin of
every numbered IC on its symbol exactly once) and the isolation barrier (no DC path from
the field nets VPRI, PGND and LINE_* to the host GND).

| Sheet | Content |
|---|---|
| [1](../../hardware/v2/sheets/sheet1-overview.svg) | Overview: block diagram, sheet index, power budget, revisions |
| [2](../../hardware/v2/sheets/sheet2-power-input.svg) | **24 V AC/DC input** (J5, PTC, RF chokes, TVS, Schottky bridge, bulk) and **isolated LM5180 flyback** → +5V |
| [3](../../hardware/v2/sheets/sheet3-usb-3v3.svg) | USB-C (VBUS sensed only), ESD, TLV62569 buck +5V → +3V3, power LED, test points |
| [4](../../hardware/v2/sheets/sheet4-usb-hub-mgmt.svg) | USB2422 hub (straps, crystal, reset) and CP2102N management UART |
| [5](../../hardware/v2/sheets/sheet5-usb-ethernet.svg) | LAN9500Ai (all 56 pins + EP), straps, 93LC56A x8 EEPROM, 25 MHz oscillator, bias, core regulator, link LED |
| [6](../../hardware/v2/sheets/sheet6-rmii-phy.svg) | PHY-to-PHY link, LAN8720AI RMII PHY, 50 MHz REF_CLK oscillator |
| [7](../../hardware/v2/sheets/sheet7-nessum.svg) | MLKHN2601DM (functional symbol), 31.25 MHz crystal, DC-DC parts, W25Q32JV firmware flash |
| [8](../../hardware/v2/sheets/sheet8-line.svg) | AFE coupling (placeholder), T1, DC block, TVS, CM-choke and GDT options, J2 |
| [9](../../hardware/v2/sheets/sheet9-test-config.svg) | Programming/debug pads, test points, mechanical, **configuration checklist**, datasheet list |

- **All sheets in one PDF:** [`schematic-v2.pdf`](../../hardware/v2/schematic-v2.pdf)
  (A3, from `make_pdf.sh`).
- **BOM:** [`bom-v2.csv`](../../hardware/v2/bom-v2.csv) — 190 fitted and 14 DNP parts, with
  **manufacturer part numbers** and a sourcing status. Per-MPN purchasing view:
  [`bom-v2-purchase.csv`](../../hardware/v2/bom-v2-purchase.csv). Notes and open items:
  [BOM.md](BOM.md).
- **Netlist:** [`netlist-v2.csv`](../../hardware/v2/netlist-v2.csv), keyed by pin number.
- **Pin numbers:** from the downloaded datasheets on every IC (list on sheet 9 and in
  [`pins-v2.csv`](../../hardware/v2/pins-v2.csv)), except the MLKHN2601DM: its datasheet
  is under NDA (M8). Y2, L4 and D3 use generic pinouts until their parts are chosen. T2's
  pins are symbolic (P1/P2/S1/S2): Würth's site refused the datasheet download.

![v2.0 overview sheet](../images/schematic-v2.png)

## 8. Power budget

| Load | Estimate |
|---|---|
| MLKHN2601DM | **0.27 W** typical (brief) |
| LAN9500Ai incl. its PHY | ~0.55 W (estimate) |
| LAN8720AI + 50 MHz oscillator | ~0.17 W (estimate) |
| USB2422 | ~0.15 W (estimate) |
| CP2102N, U10 flash, U4 EEPROM | ~0.05 W |
| LEDs, buck loss (~10 %) | ~0.14 W |
| **At +3V3 / +5V** | **~1.3 W** |
| Flyback + bridge loss (~20 %; TI Design 1: 86 % at 24 V) | ~0.3–0.5 W |
| **From the 24 V supply** | **~1.6–1.8 W ≈ 75 mA at 24 V DC** |

**Supply input (rev 0.5):**

| Item | Requirement |
|---|---|
| Input | 24 V AC 50/60 Hz or 24 V DC at J5, either polarity |
| AC range | 20.4–26.4 V rms (−15 / +10 %); 37.3 V peak at +10 % |
| DC range | 12–36 V (U12 UVLO 9.5 V on, 6.5 V off) |
| Isolation | field side (J5, VPRI, PGND) ↔ host GND ≥ 1.5 kVrms functional, through T2 (same as T1 for the line) |
| Protection | F2 PTC 0.5 A (UL 1434), L7 CM + L5/L6 DM chokes, D8 SMCJ40CA 1500 W (clamp < 65 V = LM5180 VIN max) |
| Source | SELV only; US: NEC Class 2 (≤ 30 V rms, ≤ 100 VA) |
| Ambient | **−40…+70 °C**; every IC rated −40…+85 °C or wider (R-T1); see [COMPLIANCE.md](COMPLIANCE.md) C-S5 |
| Shared pair | if the 24 V cable is also the Nessum medium, J5 and J2 may sit on one pair: L5/L6 must stay high-impedance over 2–28 MHz (R-L7) |

**Why isolated:** 24 V AC transformers, HVAC ones especially, often earth one leg, and the
host earths the USB ground. A non-isolated bridge would short one rectifier diode through
the USB cable, and it would tie the field wiring to the host ground. The isolated flyback
also keeps T1's line isolation meaningful. USB VBUS only feeds sense inputs (~0.2 mA), so
the hub, LAN9500Ai and CP2102N "self-powered" descriptors are now correct (R-U1 closed).

## 9. Host software and factory tooling

- **Linux:** `smsc95xx` (v2.0; `CONFIG_USB_NET_SMSC95XX`, in
  [`kernel.config`](../../host/linux/options-bc/kernel.config)) or `asix` (v1), `cp210x`, the same
  udev rules (they match both) and `eth2`. Check that the TI SDK image ships `smsc95xx`.
- **Factory tools:** `factory_program.py` and `factory_ui.py` take `--hw v1|v2`, with
  **v2 as the default**. With v2 the station drives the MLKHN2601DM through
  `Mlkhn2601Uart`. Until MegaChips provides the command set (M4), it stops with a clear
  message **before any MAC address is reserved**. The station header shows the hardware
  version.
- **Factory power (rev 0.5):** USB no longer powers the board. The station feeds each
  unit 24 V DC at J5 while it programs over USB (D18, DNP, is for the bench only).
- **U10 programming:** the SPI flash needs the MegaChips firmware image before or
  during production. Either pre-program it at the distributor, or program it in-circuit
  through a test-pad footprint. Add the pads at rev A once M8 says how MegaChips loads
  firmware.
- **Option A fallback (RT1062):** if M1/M2 rule out option C, the existing firmware
  carries over. Implement the MegaChips commands in the Nessum layer of
  `firmware/platform/rt1062/plat_rt1062.c`.

## 10. Plan

1. **Ask MegaChips M1 and M2** (key storage and lock, including the external flash
   and JTAG). These decide whether option C still works with this chip. Also request
   the datasheet, reference design, command set and supported PHYs (M4, M8, M9).
2. **Eval set-up:**
   - a Gen4-BPL EVK pair;
   - a LAN8720A board on the EVK's RMII, linked PHY-to-PHY to a LAN9500Ai board (EVB-LAN9500A);
   - a CP2102N on its UART, all behind a USB2422;
   - an LM5180 EVM on 24 V AC and DC, including a 24 V cable that also carries Nessum (R-L7).
   Verify `smsc95xx` → `eth2` on the AM62x, and run `iperf3` across a Nessum link on a real
   RS-485 pair (daisy chain, 800 Ω) and on a 24 V cable. Note whether that 24 V wiring is
   daisy-chain or free topology (M3).
3. **Factory backend:** implement `Mlkhn2601Uart` from the M4 command set. Decide how
   U10 gets its firmware. Then make a first run with `--hw v2`.
4. **Schematic rev A:** MLKHN2601DM pin numbers (M8), DC-DC parts, the MegaChips
   coupling network. Then layout, EMC pre-compliance (×1 channel), and key-lock
   verification from the host, including an attempt to read the key out of U10.
   The open review items are in [REVIEW.md](REVIEW.md#next-steps-in-order).
