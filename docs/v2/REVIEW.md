# v2.0 Assumption Review

**Date:** 2026-11-30 · **Applies to:** v2.0 rev 0.8 ([spec](SPECIFICATION.md), [schematic set](../../hardware/v2/sheets/))

Every assumption in the repository was reviewed: the specs, the schematics and BOMs,
the factory tools and the Linux host files. For each one this records whether it holds,
the evidence, and what should change. Fixes marked **applied** are in the rev 0.3
schematic set. The rest are open, and each names what is needed to close it.

**Rev 0.4** checked the board against the downloaded datasheets of every IC except the
MLKHN2601DM (NDA). It added pin numbers and found four more wrong assumptions (R-E6, R-E7,
R-U6, R-U7). It also changed R-U1: the hub reports self-powered, so the ≤ 100 mA rule is
not needed (see [What changed in rev 0.4](#what-changed-in-rev-04)).

**Rev 0.5** takes a new requirement: the adapter is powered from an **external 24 V AC or
DC supply**. An isolated flyback (TI LM5180) makes +5V. USB VBUS is only sensed, so the
board really is a self-powered USB device. That closes R-U1, R-P2 and R-P3 and adds
R-P4 and R-L7 (see [What changed in rev 0.5](#what-changed-in-rev-05)).

**Rev 0.7** sets the operating range to **−40…+70 °C** and replaces every part that cannot
meet it (R-T1, [What changed in rev 0.7](#what-changed-in-rev-07)). The main change is the
USB-Ethernet bridge: AX88772C → LAN9500Ai.

**Rev 0.6** adds the UL 60730-1 / CE review in [COMPLIANCE.md](COMPLIANCE.md). Its findings
use C-* IDs: the PLC line-port emissions (C-E1) and the EU Cyber Resilience Act (C-Y1) are
the high risks. The design changes it made are listed there.

## Summary

Two assumptions were **wrong** and would have stopped the board working with stock Linux:

1. **R-E1: the in-kernel `asix` driver does not support AX88772C Reverse-RMII MAC-to-MAC.**
   - Kernels 6.1 and 6.6 (the TI SDK's) require a real PHY on the AX88772C's MDIO bus,
     and drive the carrier from it.
   - Option C's central "driverless, carrier always up" premise fails as drawn.
   - **Applied fix:** the AX88772C runs with its own PHY, linked PHY-to-PHY to a LAN8720AI
     RMII PHY in front of the MLKHN2601DM.
   - The MegaChips block diagram shows exactly that ("Ether PHY"), so the fix also settles M9.
2. **R-U1: devices behind a bus-powered hub get 100 mA each in Linux.**
   - Rev 0.3: the AX88772C and CP2102N descriptors must declare ≤ 100 mA, or Linux leaves
     them unconfigured (no `eth2`, no `/dev/nessum-mgmt`).
   - **Rev 0.4, downgraded:** the USB2422 datasheet shows the hub only runs its internal
     default configuration, and that reports **self-powered**. Linux then gives each port
     500 mA, so the children configure whatever they declare. What remains is a
     USB-compliance gap: the board draws ~0.25 A from VBUS and declares almost none of it.
   - **Rev 0.5, closed:** the board now runs from 24 V and draws nothing from VBUS, so
     "self-powered" is true.

Smaller fixes applied:
- the TVS standoff (R-L1);
- a buck that tolerates low VBUS (R-P2);
- isolation and EMC requirements (R-L3, R-L4);
- CP2102N revision and GPIO configuration (R-U2, R-U3);
- industrial-grade parts (R-N8);
- in-circuit flash programming (R-N5);
- doc corrections for the v1 / option C text (R-F4).

**Still blocking:** M1/M2, whether the MLKHN2601DM can store the common key safely and
lock it. The review sharpens M1: the IC keeps its firmware in an external SPI flash
(U10), so a key stored there in clear could be read out by anyone (R-N1).

## How it was checked

| Source | Used for |
|---|---|
| Linux kernel source, tags **v6.1** and **v6.6** (`drivers/net/usb/asix_*.c`, `drivers/usb/core/hub.c`, `generic.c`) | R-E1, R-E5, R-U1 |
| MegaChips Gen4-BPL product brief and the Nessum Alliance chipset page | R-N1 to R-N8, R-L2, R-L5 |
| Distributor and vendor listings (via web search) for the AX88772C, USB2422 and CP2102N | packages, crystals, grades, end-of-life status |
| The repository itself | every TBD, placeholder and "assumed" in docs, code and BOMs |

**Datasheets used in rev 0.4** (downloaded; they give the pin numbers and the
rev 0.4 findings):

| Part | Document |
|---|---|
| AX88772C | ASIX AX88772C datasheet V1.31 (2016): pinout, EEPROM map §4, ROM defaults §4.2, regulator §6.1 |
| USB2422 | Microchip DS00001726B: pins (Table 2-2), straps §2.5, configuration §4.1 |
| LAN8720A/AI | Microchip DS00002165B: pins (Figure 2-1, Tables 2-1 to 2-7), REF_CLK modes §3.7.4 |
| CP2102N | Silicon Labs data sheet rev 1.1: QFN24 pins (Table 5.2), power and reset §2.1 |
| 93LC56C | Microchip DS21794G: pins (Table 3-1), ORG |
| TLV62569 | TI SLVSDG1C: pin functions (SOT23-5) |
| W25Q32JV | Winbond rev G: pins (§3.3, SOIC 208-mil) |
| USBLC6-2SC6 | UMW second-source sheet (pin-compatible with the ST part; st.com refused the download) |

**Not available:** the MLKHN2601DM datasheet (NDA). U2 is still a functional symbol without
pin numbers. Y2, L4 and D3 use generic pinouts until their parts are chosen.

## Findings

Status: **Wrong** (disproved) · **Risk** (plausible failure) · **Open** (unverified) · **OK** (confirmed).

### Ethernet path and Linux

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-E1** | AX88772C in Reverse-RMII works with the in-kernel `asix` driver, carrier always up ([v1 spec §2, §7](../SPECIFICATION.md), [ALTERNATIVES](../ALTERNATIVES.md), option B/C sheets) | **Wrong** | `ax88772_bind()` → `ax88772_init_phy()`: `mdiobus_get_phy(priv->mdio, priv->phy_addr)` → `"Could not find PHY"`, `-ENODEV`. The carrier comes from that PHY through phylink. Same code in 6.1 and 6.6. | **Applied:** AX88772C internal PHY ↔ AC-coupled PHY-to-PHY ↔ LAN8720AI (U11) ↔ RMII ↔ MLKHN2601DM. Rejected alternatives: ASIX's out-of-tree driver (breaks "driverless"), or patching the kernel. |
| R-E2 | MLKHN2601DM RMII works MAC-to-MAC without a PHY (v2 M9) | **Resolved by R-E1** | The brief's block diagram connects the RMII MAC to an "Ether PHY" | U11 answers MDIO. REF_CLK: see R-E6. |
| R-E3 | Two PHYs can be linked on the board without magnetics | **Risk** | Common practice with AC coupling. Drive types differ: the LAN8720A is current-mode; the AX88772C PHY type is not known. | **Applied:** C42–C45 100 nF coupling, R40–R47 49.9 Ω bias (DNP for a voltage-mode PHY). Validate link margin on the eval set-up. Fallback: a small dual 10/100 transformer between the PHYs. |
| R-E4 | Linux carrier reflects the Nessum link | **Open** (trade-off) | With PHY-to-PHY the carrier is the on-board link, up whenever the board is powered | Improvement: if the MegaChips firmware can drop the U11 link (MDIO power-down, or NESSUM_PHY_RST_N via R51) while the PLC link is down, the Linux carrier would follow Nessum. Ask with M5. |
| R-E5 | MAC sits at EEPROM byte offset 0x08, bytes in order (`optionc.LAYOUT`; v1 AX88772C since rev 0.7, v2 see R-T1) | **OK (kernel + datasheet)** | Kernel: for 0b95:772b the driver sets `FLAG_EEPROM_MAC` and reads words 04h–06h; ethtool maps word *i* to bytes 2*i*, 2*i*+1. Datasheet §4.1.3, Table 5: MAC0 is the low byte of word 04h. The checksum (word 18h, low byte) covers words 07h–0Eh only, so a MAC write leaves it valid. | **Applied:** `LAYOUT_VERIFIED = True` in `optionc.py` (R-F2). |
| **R-E6** | LAN8720A sources the 50 MHz REF_CLK from a 25 MHz crystal (rev 0.3, nINTSEL = 0) | **Wrong** | DS00002165B §3.7.4.2: "REF_CLK Out Mode is not part of the RMII Specification. Timing in this mode is not compliant"; it needs a timing analysis with the MAC, and we have no MLKHN2601DM timing data | **Applied:** REF_CLK In mode (nINTSEL = 1, R53 pull-up). Y2 50 MHz oscillator fitted, star-fed to U11 XTAL1/CLKIN (R55) and U2 REF_CLK (R56). XTAL2 NC (DS). Y5, C48/C49 removed. |
| **R-E7** | AX88772C functional pinout (rev 0.3 symbol; the AX88772C left the v2 board in rev 0.7, R-T1) | **Wrong in five places** | Datasheet V1.31 Table 1 | **Applied** (sheet 5, all 64 pins): (1) one EEDIO pin (40) drives U4 DI and reads U4 DO, not separate EEDI/EEDO; (2) two 12.1 kΩ 1 % bias resistors, RSET_BG (5) and RREF (58); (3) the on-chip regulator makes 1.8 V on V18F (51), which feeds VCCK, VCC18A and VCC18A_PLL and needs ≥ 3.3 µF (§6.1); (4) V_BUS (50) must see bus power; (5) SD, TEST0/1 and X1 to GND, X2 and TCLK_* NC. The link LED sits on MFA2/RMII_N (19), which is also the mode strap: it must read high at reset, so the LED hangs from +3V3. LQFP-64 has no exposed pad. |

### USB, hub and power

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-U1** | The hub's children just work (not addressed anywhere) | **Closed in rev 0.5** (wrong in rev 0.2, compliance note in rev 0.4) | `hub.c`: a bus-powered hub gets `mA_per_port = unit_load` (100 mA); a self-powered one gets 500 mA. `generic.c` skips configurations whose `bMaxPower` exceeds that. USB2422 DS §4.1: only the internal default configuration (plus NON_REM straps) is available without an SMBus master, and with CFG_SEL = 0 the "hub descriptors indicate the hub as self-powered" (MAXPS = 01h, 2 mA). The AX88772C ROM default is self-powered too (DS §4.2). | Linux configures both children whatever they declare, so rev 0.3's ≤ 100 mA rule is **not needed**. Keep realistic values (CP2102N ≤ 100 mA). Rev 0.4's open point (~0.25 A drawn from VBUS while declaring ~2 mA) is **gone in rev 0.5**: power comes from 24 V (R-P4), VBUS is only sensed (~0.2 mA), and the self-powered descriptors of the hub, the AX88772C and the CP2102N (configured self-powered) are all true. |
| R-U2 | "CP2102N" (BOM) | **Fixed** | One distributor lists the A01 QFN-24 as end-of-life | **Applied:** CP2102N-A02-GQFN24 |
| R-U3 | CP2102N GPIO.0 drives NESSUM_RST_N (option C sheet) | **Risk** | GPIOs default to modem/RS-485 functions unless configured; a low or floating reset holds the Nessum IC off | **Applied:** R60 pull-up + C62 delay; one-time configuration (push-pull, reset state high) in the sheet 9 checklist. Open: the station must check it (R-F1). |
| R-U4 | USB2422 straps select non-removable ports and the default configuration | **Closed by R-U6** | USB2422 DS §2.5, §4.1 | See R-U6. |
| **R-U6** | USB2422 straps and pins (rev 0.3: NON_REM[1:0] = 11, CFG_SEL[1:0], HS_IND, TEST and VDDA33 pins, OCS pull-ups) | **Wrong** | DS Table 2-2: NON_REM[1:0] = 11 is **reserved**; 10 means ports 1 and 2 are non-removable. The USB2422 has one CFG_SEL (pin 14), and no HS_IND, TEST or VDDA33 pins (rev 0.3 used the USB251x pin set). OCS1/2_N have internal pull-ups. Pin 6 is NC (no trace). Pin 9 needs 1.0 µF, CRFILT needs 1.0 µF, PLLFILT ≤ 0.1 µF, RBIAS 12.0 kΩ 1 %. VBUS_DET wants a 2:1 divider (100k/100k). | **Applied** (sheet 4): R15 47k up on NON_REM1 (13), R14 47k down on NON_REM0 (17, which becomes SUSP_IND after reset and must not be tied to VDD33), R16 10k down on CFG_SEL (14). R17–R19 removed. C18 on PLLFILT, C14 1 µF on pin 9, R12 100k. |
| **R-U7** | CP2102N hook-up (rev 0.3: 10 kΩ RSTb pull-up, 47k/100k VBUS divider, partial pin set) | **Wrong in part** | DS rev 1.1 §2.1: "a 1 kΩ pull-up on the RSTb pin is recommended"; 4.7 µF + 0.1 µF on each power pin; the self-powered diagram uses a 22.1k/47.5k VBUS divider (VBUS max VIO + 2.5 V). | **Applied** (sheet 4): R24 1k, R20/R21 22.1k/47.5k, C20/C21 and C25/C24 (4.7 µF + 0.1 µF) on VDD/VREGIN and VIO, every QFN24 pin drawn (RI, DTR, DSR, DCD, the NC pins). |
| R-U5 | USB-C receptacle on the adapter (v1 sheets) | **Open** | The form factor (Q6) was never decided | Kept USB-C sink (R1/R2). A USB-A plug variant just drops R1/R2. |
| R-P1 | Power "TBD, expected well inside the budget" | **Estimated** | Brief: MLKHN2601DM 0.27 W. PHY-to-PHY adds ~0.3 W (AX88772C PHY + LAN8720A). | ~1.2 W total ≈ 0.24 A from VBUS (sheet 1). Measure on first boards. |
| R-P2 | "Buck 5 V → 3.3 V ≥ 1 A" (unspecified) | **Closed in rev 0.5** | USB 2.0 allows VBUS down to 4.40 V at a low-power device; many 5 V bucks need ≥ 4.5 V | TLV62569 kept. Its input is now the isolated +5V (±1.5 %), clamped by D17 (5.6 V) under its 6 V maximum: no USB hot-plug ringing reaches it. |
| R-P3 | 10 µF on VBUS (v1 sheets) | **Closed in rev 0.5** | USB 2.0 limits VBUS capacitance at attach to 10 µF | VBUS now carries only C6 100 nF and the sense dividers. |
| **R-P4** | The adapter is powered from USB VBUS (v1, v2 ≤ rev 0.4) | **Changed requirement (rev 0.5)** | New requirement: an external **24 V AC or DC** supply. 24 V AC transformers (HVAC especially) often earth one leg. The host earths USB GND through its own supply. A non-isolated bridge rectifier tied to USB GND would then short one rectifier diode through the USB cable, and in the DC case it would join the field and host grounds. | **Applied** (sheet 2): J5 (either polarity) → F2 PTC → L5/L6 → D8 SMBJ40CA → D10–D13 Schottky bridge → C80 220 µF → **U12 LM5180 isolated PSR flyback** (TI Design 1: 10–65 V in, 5 V 1 A, ≥ 1.5 kVrms transformer T2) → +5V → U5 → +3V3. The field side (VPRI, PGND) is isolated like the line side; a new ERC rule rejects any DC path from VPRI/PGND/LINE_* to the host GND. D18 (DNP) runs the board from VBUS on the bench. Open: T2 pin numbers (Würth's site refused the datasheet download), the input range in the system spec, and measuring ripple, efficiency and conducted noise. |

### Line interface

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-L1** | TVS "36–40 V standoff" (v1 spec §6, sheets) | **Wrong at the low end** | 24 V AC +10 % = 26.4 V rms → 37.3 V peak, above a 36 V standoff | **Applied:** SMBJ40CA (40 V standoff). C3/C4 rated 100 V, above its ~65 V clamp. |
| R-L2 | AFE → transformer coupling "per vendor reference" | **Open** | The brief: line driver, band-pass filter and 800 Ω RX termination are on-chip; no reference schematic | Placeholder network R90–R93, C90/C91 (sheet 8). Replace with the MegaChips reference design (M8). |
| R-L3 | EMC: "stay out of amateur/broadcast bands, pre-compliance" | **Open → [C-E1](COMPLIANCE.md)** | The brief cites EN 50561-1, which covers in-home power-line PLC, not RS-485 pairs or 24 V wiring | Use the ×1 channel (2–28 MHz) and plan conducted emissions on the line port (CISPR 32 route) for the target region. Fit L4 (CM choke, DNP) if needed. |
| R-L4 | "Functional isolation" via T1 (no rating) | **Fixed** | Field wiring picks up surges and ground offsets | **Applied:** T1 ≥ 1.5 kV rms between windings, ≥ 2 mm creepage, copper-free slot under T1. |
| R-L5 | One board variant for both media | **Open** | Brief: 800 Ω RX "mainly used in daisy chain networks", 200 Ω "for free topology" | MLKHN2601DM (800 Ω) for RS-485 pairs. A MLKHN2501DM (200 Ω) BOM variant for free-topology 24 V wiring; confirm pin compatibility and mixing rules (M3). |
| R-L6 | Surge protection adequate for long runs | **Open** | No surge levels defined | D3 3-electrode GDT (DNP) drawn. Define IEC 61000-4-5 levels per installation class. Rev 0.5: the 24 V input (J5) needs the same levels. Rev 0.6: D8 is now an SMCJ40CA (1500 W); see [COMPLIANCE.md](COMPLIANCE.md) C-E3. |
| **R-L7** | The supply does not disturb the PLC signal (rev 0.5) | **Risk** | When the 24 V cable is also the Nessum medium, J5 sits on the PLC pair. A rectifier and bulk capacitor there short the 2–28 MHz signal, and the flyback's switching harmonics land on the same wiring. | **Applied:** L5/L6 in series with J5, ahead of D8, the bridge and C80. Open: L5/L6 must stay high-impedance (≫ the line impedance) over 2–28 MHz while carrying ≥ 1 A peak. One 100 µH part may self-resonate in the band, so a two-stage choke may be needed. Measure the conducted noise on J5 and the PLC throughput with J2 and J5 on one pair. Check against the MegaChips reference design (M8). |

### Nessum IC

| ID | Assumption (where) | Status | Evidence | Fix / improvement |
|---|---|---|---|---|
| **R-N1** | The IC stores the network key non-readably (M1) | **Open, blocking** | The firmware lives in external U10; the chip has OTP + AES-GCM | Ask MegaChips: key in OTP, or encrypted with an OTP key? Test it: read U10 after programming and search it for the key. |
| **R-N2** | The key can be locked (M2) | **Open, blocking** | Brief lists JTAG and an "Ethernet & Serial Bridge" stack | The lock must cover UART, Ethernet-side management and JTAG, plus secure boot so a reflashed U10 can't bypass it. J4 debug pads are DNP. |
| R-N3 | Management goes over the UART (CP2102N) | **Open, improvement** | The software stack includes HTTPd, SNMP, TFTP, DHCP: the IC may be manageable over Ethernet | If the key and status can be handled over `eth2`, the CP2102N, hub and UART exposure could go. That saves cost and ~0.2 W, but the key lock must then hold on the Ethernet side (M4). |
| R-N4 | UART0 is the command interface | **Open** | The chip has three UARTs | Ask with M4. UART1 is routed to J4 for debug. |
| R-N5 | Firmware in U10 at production | **Fixed** | Needed by the 2–4 MB external flash | **Applied:** J3 pogo pads (SPI + reset hold), R63 keeps /CS high in reset, R64 clock series resistor. Alternative: pre-programmed flash. |
| R-N6 | Boot-mode straps | **Open** | No pinout | R65/R66 DNP placeholders |
| R-N7 | v1 (SC1320A) and v2 units interoperate (M6) | **Open** | Both IEEE 1901-2020, different vendors | Don't mix on one cable until confirmed |
| R-N8 | Operating temperature (never specified) | **Closed by R-T1** | MLKHN2601DM −40…+85 °C; AX88772CLF 0…70 °C | Requirement set in rev 0.7: −40…+70 °C ambient. See R-T1. |
| **R-T1** | Every part handles −40…+70 °C (new requirement, rev 0.7) | **Wrong for U1; unspecified for several passives** | **U1:** AX88772C datasheet V1.31 §8 lists only AX88772CLF, "Commercial grade 0 °C to +70 °C". An "AX88772CLI" appears in one aggregator listing only ("Contact Mfr"), with no datasheet and no stock. **The rest:** grades confirmed in each datasheet (table below). Crystals, the oscillator, USB-C receptacles and LEDs are often sold in −20/−30 °C grades, and X5R is rated only to +85 °C. With ~15 K internal rise at +70 °C, parts need ≥ +85 °C. | **Applied:** U1 → **Microchip LAN9500AI-ABZJ** (−40…+85 °C, DS00001875D; active at distributors; in-kernel `smsc95xx` 0424:9e00, which reads the MAC from EEPROM 01h–06h and needs its internal PHY: same PHY-to-PHY design). U4 → 93LC56A (x8, required by the LAN9500A). All X5R → X7R/X7S. C80 → hybrid polymer −55…+105 °C. Crystals, Y2, J1, J2/J5, LEDs, PTC, chokes and transformers specified −40 °C or lower. A new generator check fails if any IC's recorded grade does not cover −40…+85 °C. Factory tool: `optionc` handles both bridges (v1 AX88772C, v2 LAN9500Ai); udev rules, check script and kernel config match `smsc95xx`. Open: thermal check of the enclosure at +70 °C (internal rise ≤ 15 K); whether the TI SDK image ships `smsc95xx`. |

### Factory tooling and documentation

| ID | Assumption (where) | Status | Fix / improvement |
|---|---|---|---|
| R-F1 | The station only writes and verifies the MAC (`optionc.py`) | **Open, narrowed** | The EEPROM map is now known (datasheet §4). Because of R-U1 (rev 0.4), no power field has to be written for Linux. The PHY mode is a pin strap (pin 19), not an EEPROM field. Still open: check the CP2102N configuration (GPIO.0 push-pull high, R-U3). Improvement: write a full AX88772C image (strings, serial) with a valid checksum. A blank image falls back to the ROM defaults (§4.2), but Linux still gets the right MAC: `asix_devices.c` (v6.6) reads words 04h–06h at bind and writes them to the node-ID register in the reset path (`AX_CMD_WRITE_NODE_ID`). |
| R-F2 | `LAYOUT_VERIFIED = False` blocks production | **Resolved** | The datasheet confirms the offset (R-E5), and the checksum does not cover the MAC. **Applied:** `LAYOUT_VERIFIED = True`. |
| R-F3 | No record of the Nessum firmware image per unit | **Open, improvement** | Log the U10 image version and hash next to the MAC and key fingerprint |
| R-F4 | v1 docs say Reverse-RMII gives a driverless port with carrier always up | **Wrong** | **Applied:** correction notes in the [v1 spec](../SPECIFICATION.md), [ALTERNATIVES](../ALTERNATIVES.md), README and `host/linux/options-bc/README.md` |
| R-A1 | Option A (RT1062) MAC-to-MAC to the Nessum IC | **Open** | If option A is revived for v2, it needs the same RMII PHY (or a confirmed MAC-to-MAC mode, M9) |
| R-D1 | "AES-128 assumed" (tools) | **OK for v2** | The brief confirms AES-128. Comments updated. |

## What changed in rev 0.3

- **New:** `hardware/v2/netlib.py` and `gen_board.py`. One model generates
  7 sheets (`hardware/v2/sheets/`), `bom-v2.csv`, `netlist-v2.csv`, and the A3 PDF
  (`schematic-v2.pdf`, via `make_pdf.sh`).
- **ERC on every run:** no single-connection nets, no unconnected parts, no duplicate
  designators. It caught R51 missing while the sheets were being drawn.
- **Superseded:** `hardware/v2/gen_v2.py` and `schematic-v2.svg` (the rev 0.1/0.2
  architecture sheet with Reverse-RMII). Removed.
- **Docs:** v2 spec updated (§1, §4–§8), with correction notes in the v1 documents.
  `optionc.py` and the tool comments updated.

## What changed in rev 0.4

- **Pin numbers** from the downloaded datasheets on U1, U4, U5, U7, U8, U10, U11, D2, plus
  Y2, L4 and D3 (generic until their parts are chosen). U2 (MLKHN2601DM, NDA) stays a
  functional symbol.
- **New ERC rule:** every pin of every numbered IC must be on its symbol exactly once,
  connected or NC.
- **New output:** `hardware/v2/pins-v2.csv` lists each IC pin with its number, datasheet
  name, net and source document. `netlist-v2.csv` is now keyed by pin number and has a
  pin-name column.
- **Fixes from the datasheets:** R-E6 (REF_CLK In), R-E7 (AX88772C pinout), R-U6 (USB2422
  straps), R-U7 (CP2102N), R-U1 downgraded, R-E5/R-F2 closed.
- **Sheets:** 8 instead of 7. The Ethernet sheet split into sheet 4 (AX88772C) and sheet 5
  (PHY-to-PHY, LAN8720AI, 50 MHz clock), so Nessum is sheet 6, line is 7, test/config is 8.

## What changed in rev 0.5

- **New requirement:** external 24 V AC or DC supply (R-P4). New sheet 2: J5, input
  filter, Schottky bridge, LM5180 isolated flyback (U12, T2) → +5V. Sheet 3 (USB-C, buck)
  now takes +5V; F1/FB1 are gone and VBUS is only sensed.
- **Closed:** R-U1 (the board really is self-powered), R-P2, R-P3.
- **New:** R-L7 (supply on the PLC pair), and an ERC rule that keeps the field side
  (VPRI, PGND, LINE_*) off the host GND. Only T1, T2, the DNP Y-capacitor C85 and the
  DNP GDT D3 may cross the barrier.
- **Sheets:** 9. The new sheet 2 shifts the old sheets 2–8 to 3–9.
- **Datasheet:** TI LM5180 SNVSB06D (pin numbers, Design 1 values). The T2 transformer
  datasheet could not be downloaded, so its pins are symbolic.

## What changed in rev 0.7

- **Requirement:** −40…+70 °C ambient. Every IC must be rated −40…+85 °C or wider,
  leaving ~15 K for internal rise.
- **U1 AX88772CLF → LAN9500AI-ABZJ** (R-T1). New sheet 5 covers all 56 pins and the EP,
  with these items from the datasheet:
  - straps PHY_SEL (internal PHY), PWR_SEL (self-powered via R33), EEP_SIZE;
  - EECS pull-down;
  - VBUS_DET to +3V3;
  - 12.0 kΩ EXRES and USBRBIAS;
  - core regulator with ferrite-fed VDDPLL and VDDUSBPLL.
- **U4 93LC56C (x16) → 93LC56A (x8).** The factory writes the MAC at bytes 01h–06h.
- **Passives:** X7R/X7S instead of X5R, a polymer bulk capacitor, and −40 °C ratings on the
  crystals, oscillator, connectors, LEDs, PTC, chokes and transformers.
- **Generator:** temperature-grade check, plus a grade column in the sheet 9 datasheet table.
- **Host:**
  - `optionc` bridges per hardware version;
  - tests for both bridges (107 pass);
  - udev helper and rules, `check-adapter.sh` and `kernel.config` updated for `smsc95xx`.

| IC | Part | Rated (datasheet) |
|---|---|---|
| U1 | LAN9500AI-ABZJ | −40…+85 °C (DS00001875D) |
| U2 | MLKHN2601DM | −40…+85 °C (Gen4-BPL brief) |
| U4 | 93LC56A-I/SN | −40…+85 °C (DS21794G) |
| U5 | TLV62569 | TJ −40…+125 °C (SLVSDG1C) |
| U7 | USB2422-I/MJ | −40…+85 °C (DS00001726B) |
| U8 | CP2102N-A02-GQFN24 | −40…+85 °C (grade G) |
| U10 | W25Q32JVSSIQ | −40…+85 °C (I grade, rev G) |
| U11 | LAN8720AI | −40…+85 °C (DS00002165B) |
| U12 | LM5180 | TJ −40…+150 °C (SNVSB06D) |
| D2 | USBLC6-2SC6 | TJ −55…+125 °C |

## What changed in rev 0.8

- **BOM with manufacturer part numbers.** `bom-v2.csv` gains manufacturer, MPN, alternate
  and status columns. A new `bom-v2-purchase.csv` lists one line per MPN. Generation fails
  for a part without a sourcing entry. Details and open items: [BOM.md](BOM.md).
- **Changes from choosing the parts:**
  - Y1 is now a 25 MHz oscillator (ECS-2520MV, −40…+85 °C) driving XI through R35. XO is
    left open (DS §8.7), so C31 is gone and C30 decouples Y1.
  - L1 is the TLV62569 datasheet's 4 × 4 mm XAL4020.
  - C80 is a −55…+105 °C AEC-Q200 electrolytic (Panasonic EEE-FK1J221AQ).
  - C81 is X7S (LM5180 Design 1 part).

## Next steps (in order)

1. **MegaChips:** M1/M2 (key storage and lock, incl. U10 and JTAG), M4 (management path,
   possibly over Ethernet), M8 (datasheet, reference design), M10 (field firmware update,
   needed for the EU CRA).
   **Test lab:** the standard route for the PLC line port ([COMPLIANCE.md](COMPLIANCE.md)).
2. **Eval set-up:** MegaChips EVK + a LAN8720A board + a LAN9500A board (EVB-LAN9500A) linked PHY-to-PHY
   (R-E3), on an AM62x with the stock kernel. Check that `eth2` binds, that the children
   configure behind the USB2422, and that `iperf3` runs over a real RS-485 pair. Add an
   LM5180 EVM on 24 V AC and DC, and on a 24 V cable that also carries the Nessum signal
   (R-L7).
3. **Rev A:**
   - U2 pin numbers and the MegaChips coupling network (M8, R-L2);
   - footprints, and the parts for Y2, L4 and D3;
   - T2 pin numbers, and the L5/L6 choke choice for a shared 24 V / PLC pair (R-L7);
   - surge levels (R-L6); a thermal check at +70 °C ambient in the enclosure (R-T1);
   - W25Q32JV availability (some distributors list the SSIQ as NRND).
