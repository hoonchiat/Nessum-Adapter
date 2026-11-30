# USB 2.0 ↔ Nessum Adapter

A small USB 2.0 High-Speed dongle that gives a **TI AM62x** (Cortex-A53) Linux system a
**Nessum** (IEEE 1901 wavelet-OFDM, formerly *HD-PLC*) wired link over existing field
wiring: an **RS-485 twisted pair** or a **low-power 24 V AC/DC cable**.

> **Version 2.0 (current design, draft): MegaChips MLKHN2601DM.** v2.0 keeps option C
> below and replaces v1's Socionext SC1320A with the MegaChips **MLKHN2601DM**.
> **Rev 0.3** applies the [assumption review](docs/v2/REVIEW.md): the AX88772C uses its
> internal PHY, linked PHY-to-PHY to a LAN8720AI RMII PHY. Reverse-RMII does not work with
> the in-kernel driver. **Rev 0.4** adds datasheet pin numbers to every IC except the
> MLKHN2601DM (NDA), with the fixes the datasheets called for. **Rev 0.5** powers the
> adapter from an **external 24 V AC or DC supply** through an isolated flyback; USB VBUS
> is only sensed. **Rev 0.6** adds a [UL 60730-1 / CE compliance review](docs/v2/COMPLIANCE.md).
> **Rev 0.7** rates the board for **−40…+70 °C**: the AX88772C (0…70 °C only) is replaced
> by the Microchip **LAN9500Ai** (in-kernel `smsc95xx`). **Rev 0.8** adds manufacturer part
> numbers to the BOM ([`docs/v2/BOM.md`](docs/v2/BOM.md)).
> The full **9-sheet schematic set** is in [`hardware/v2/`](hardware/v2/)
> ([PDF](hardware/v2/schematic-v2.pdf)). The MLKHN2601DM is
> Gen4-BPL Nessum, IEEE 1901-2020, Multihop, 800 Ω RX for daisy-chained wiring, QFN64,
> single 3.3 V, 0.27 W. MegaChips' product brief confirms the RMII MAC + UART datapath.
> New on the board: a 2–4 MB SPI flash for the IC's firmware; no external line driver.
> The MLKHN2601DM pinout (full datasheet) and the key-lock answer (M1/M2) are still pending. See
> [`docs/v2/SPECIFICATION.md`](docs/v2/SPECIFICATION.md) and
> [`docs/v2/REVIEW.md`](docs/v2/REVIEW.md). The rest of this page
> describes the shared option C design. Where it names the SC1320A, that is v1; v2.0
> uses the MLKHN2601DM.

**Selected design: option C.** One USB plug, one on-board USB hub, and two standard
bridge chips, with **no microcontroller and no firmware**:

- **ASIX AX88772C** (USB ↔ Ethernet). v2.0: its internal PHY, linked PHY-to-PHY to a
  LAN8720AI RMII PHY at the Nessum IC. (v1 drew Reverse-RMII MAC-to-MAC, which the in-kernel
  driver does not support: [R-E1](docs/v2/REVIEW.md).)
  Linux's in-kernel `asix` driver makes it a **standard Ethernet port, `eth2`**.
  Existing networking software works unchanged.
- **Silicon Labs CP2102N** (USB ↔ UART to the Nessum IC). The in-kernel `cp210x`
  driver gives `/dev/nessum-mgmt` for link status and for factory programming of the
  network key.

Each unit's **MAC (from the address block of its production run) and the common Nessum
network key are programmed at the factory**. Two trade-offs of option C are accepted and
recorded in the [spec §2](docs/SPECIFICATION.md#2-assumptions--clarifications):

- **MAC:** it lives in the AX88772C's EEPROM and **cannot be hardware-locked**, so root on
  the host can change it.
- **Key lock:** keeping the network key unreadable and unchangeable must be done by the
  **SC1320A itself**. Confirming that with Socionext is the go/no-go for option C. If it
  can't, the fallback is option A, the microcontroller design, which is kept in this repo.

> **Status:** Requirements, architecture, rev 0 schematics for v2.0 and options A/B/C, host
> integration, and factory tooling with the option C backend. There is no rev A
> schematic yet. Still pending: the SC1320A key/lock commands (S4) and confirmation of
> the AX88772C EEPROM layout. Open questions are in
> [`docs/SPECIFICATION.md` §9](docs/SPECIFICATION.md#9-open-questions).

## At a glance

| | |
|---|---|
| **Host** | TI AM62x, TI Processor SDK Linux. In-kernel `asix` + `cp210x` + DWC3/AM62 USB host |
| **Host interface** | USB 2.0 High-Speed, USB-C or USB-A plug; on-board USB2422 2-port hub |
| **Host view** | `eth2` (asix) + `/dev/nessum-mgmt` (cp210x → SC1320A UART) |
| **Link state** | v2.0: carrier follows the on-board PHY-to-PHY link (up when powered); the real Nessum state is read over `/dev/nessum-mgmt` |
| **MAC address** | Factory-programmed per production run into the AX88772C EEPROM (duplicate-free allocation, append-only log); not hardware-lockable |
| **Network key** | One common key, factory-programmed into the SC1320A over the CP2102N; lock must be provided by the SC1320A |
| **Nessum IC** | **v2.0: MegaChips MLKHN2601DM** (Gen4-BPL, IEEE 1901-2020, Multihop, 800 Ω RX, QFN64, 3.3 V, 0.27 W, + 2–4 MB SPI flash). See [v2 spec](docs/v2/SPECIFICATION.md). v1: Socionext SC1320A ([spec §4.1](docs/SPECIFICATION.md#41-nessum-ic-selection)). |
| **Line side** | Existing RS-485 twisted pair **or** 24 V AC/DC cable. Coupling transformer + DC-blocking caps + TVS, 2-pin terminal block. SELV only, no mains. |
| **Power** | USB bus-powered (budget 2.5 W; estimate TBD from datasheets) |

## Block diagram

```
 ┌──────────── Linux host (TI AM62x) ──────────────────┐
 │  asix    ──► eth2   (eth0/eth1 = CPSW)              │
 │  cp210x  ──► /dev/nessum-mgmt                       │
 └──────────────────────┬──────────────────────────────┘
                        │ USB 2.0 HS
 ┌──────────────────────▼──────────────────────────────┐
 │  USB2422 2-port hub                                 │
 │     port 1 ─► AX88772C       port 2 ─► CP2102N      │
 └───────────┬───────────────────────────┬─────────────┘
 v2.0: PHY-to-PHY → LAN8720AI → RMII   UART │  RESET / INT (CP2102N GPIO)
 ┌───────────▼───────────────────────────▼─────────────┐
 │  Nessum IC: MegaChips MLKHN2601DM (v2.0)            │
 │             (v1: Socionext SC1320A)                 │
 └───────────────────────┬─────────────────────────────┘
                         │ coupling xfmr + DC-block caps + TVS
                    ═════╧═════  RS-485 twisted pair  |  24 V AC/DC cable
```

## Schematic

**v2.0 rev 0.8:** 9 sheets in [`hardware/v2/sheets/`](hardware/v2/sheets/) (all in one
[PDF](hardware/v2/schematic-v2.pdf)), with BOM [`bom-v2.csv`](hardware/v2/bom-v2.csv),
purchasing BOM [`bom-v2-purchase.csv`](hardware/v2/bom-v2-purchase.csv) (both with manufacturer
part numbers, see [`docs/v2/BOM.md`](docs/v2/BOM.md)), netlist
[`netlist-v2.csv`](hardware/v2/netlist-v2.csv) and pin table
[`pins-v2.csv`](hardware/v2/pins-v2.csv). Every IC except the MLKHN2601DM (NDA) carries
datasheet pin numbers. They are generated from one model by
[`hardware/v2/gen_board.py`](hardware/v2/gen_board.py), with an electrical-rule check on
every run, including pin coverage and the isolation barrier (24 V input and line vs. host
ground). Review of all assumptions: [`docs/v2/REVIEW.md`](docs/v2/REVIEW.md).

[![v2.0 overview sheet](docs/images/schematic-v2.png)](hardware/v2/sheets/sheet1-overview.svg)

**v1:** [`hardware/options/schematic-option-c.svg`](hardware/options/schematic-option-c.svg) is the
rev 0 (architecture-level) schematic of option C with the SC1320A: every part and net, with
signal names but no pin numbers yet. Pin names are functional until the datasheets are
in hand. It is generated by [`hardware/gen_options.py`](hardware/gen_options.py).

[![Option C schematic rev 0](docs/images/schematic-option-c.png)](hardware/options/schematic-option-c.svg)

[`docs/ALTERNATIVES.md`](docs/ALTERNATIVES.md) compares option C with option A (RT1062
microcontroller, the fallback: [schematic](hardware/schematic.svg)) and option B
(AX88772C only, key loaded by a factory fixture).

## Factory programming

Production is organised in runs, each with its own MAC block and unit quantity. The run
logic (duplicate-free MAC allocation, reserve-before-write log, overlap and common-key
checks) and the browser UI for the line are done and tested:

```sh
host/tools/factory_ui.py --key-file nessum-common.key --log production-log.csv
# open http://127.0.0.1:8080
```

![Production station UI](docs/images/factory-ui-pass.png)

The **option C backend** ([`host/tools/optionc.py`](host/tools/optionc.py), the default)
finds each unit by USB topology, writes the MAC into the AX88772C EEPROM and reads it
back, and verifies it in hardware after the operator re-plugs the unit (RE-PLUG TO
VERIFY → **VERIFIED**). **Labels only after VERIFIED is enforced:** the station never
reveals a MAC before verification, and won't program another unit while one is waiting.
**Label printing** (QR code, MAC, serial, run, Code 128 barcode) is available from VERIFIED on:
through the browser to any printer, or as ZPL straight to a Zebra-compatible thermal
printer (`--printer zpl:tcp://HOST`). Every print and reprint is logged. `--hw v2` (the default) targets v2.0 boards with the
MLKHN2601DM; `--hw v1` targets the SC1320A. Still pending before production: the Nessum
IC's key/lock commands (v2: [M4](docs/v2/SPECIFICATION.md#4-questions-for-megachips);
v1: spec S4). The bridge EEPROM layouts (AX88772C on v1, LAN9500Ai on v2) are
confirmed against the datasheets and the kernel drivers. See
[`docs/ALTERNATIVES.md` §4](docs/ALTERNATIVES.md#4-factory-programming-changes-b-and-c).

## Layout

| Path | Contents |
|---|---|
| [`docs/v2/SPECIFICATION.md`](docs/v2/SPECIFICATION.md) | **v2.0**: changes from v1, MLKHN2601DM facts, assumptions, questions for MegaChips, plan |
| [`docs/v2/BOM.md`](docs/v2/BOM.md) | **v2.0** BOM notes: manufacturer part numbers, sourcing status, open (TBD) items |
| [`docs/v2/COMPLIANCE.md`](docs/v2/COMPLIANCE.md) | **v2.0** UL 60730-1 / CE review: what applies, risks, design fixes, test plan |
| [`docs/v2/REVIEW.md`](docs/v2/REVIEW.md) | **v2.0** review of every assumption: evidence, fixes applied in rev 0.3–0.5, open items |
| [`hardware/v2/`](hardware/v2/) | **v2.0** 9-sheet schematic set, PDF, BOM, netlist, pin table (`gen_board.py`, `netlib.py`) |
| [`docs/SPECIFICATION.md`](docs/SPECIFICATION.md) | v1: requirements, architecture (option C), IC selection, line interface, USB definition, open questions, plan |
| [`docs/ALTERNATIVES.md`](docs/ALTERNATIVES.md) | Options A / B / C compared: drivers, link state, key and MAC lock, factory flow, Socionext decision questions |
| [`hardware/options/`](hardware/options/) | **Option C** (selected) and option B schematics (`gen_options.py`) and BOMs |
| [`hardware/schematic.svg`](hardware/schematic.svg), [`hardware/bom.csv`](hardware/bom.csv) | Option A (fallback) schematic (`gen_schematic.py`) and BOM |
| [`host/linux/options-bc/`](host/linux/options-bc/) | **Option C** host files: `asix`/`cp210x` kernel config, udev naming (`eth2`, `/dev/nessum-mgmt`) |
| [`host/linux/`](host/linux/) | networkd config for `eth2`, bring-up check; option A kernel/udev/`.link` files |
| [`host/tools/`](host/tools/) | `factory_program.py` + `factory_ui.py`/`.html` (runs, log, UI), `optionc.py` (option C backend), `labels.py` (labels, Code 128, printers), `qr.py` (QR encoder), `fake_optionc.py` / `fake_adapter.py` (simulators), `nessumctl.py` (option A), tests |
| [`docs/MANAGEMENT.md`](docs/MANAGEMENT.md), [`firmware/README.md`](firmware/README.md) | Option A only: MCU console protocol, MAC/key lock, firmware plan |

## Tests

```sh
cd host/tools && python3 -m unittest -v
```

## License

Licensed under the [Apache License, Version 2.0](LICENSE).
