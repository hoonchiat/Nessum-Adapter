# v2.0 Compliance Review: UL 60730-1 and CE

**Date:** 2026-11-30 · **Applies to:** v2.0 rev 0.7 ([spec](SPECIFICATION.md),
[schematic set](../../hardware/v2/sheets/), [assumption review](REVIEW.md))

This is a **design review against the requirements of the standards**. It is not a test
report and does not replace certification. It records what applies, where the design
stands, what was changed in rev 0.6, and what a test lab must still confirm.

Several numeric test levels sit in paywalled tables: EN 60730-1 Annex ZD (immunity
levels), IEC/UL 60730-1 H.26, and EN 55032 Annex A (emission limits). Where this review
needs a level it names the table. Values marked *generic* come from the generic EMC
standards and are a planning assumption only. Agree the actual standard route and
levels with the lab before pre-compliance testing.

## Summary

| Area | Risk | Why |
|---|---|---|
| Electrical safety (shock) | **Low** | Every circuit is SELV. The highest voltage is 24 V AC +10 % = 26.4 V rms (37.3 V peak), or ≤ 36 V DC. There are no mains and no hazardous voltages, so this is a Class III control with no protective earth. |
| Fire / abnormal operation | **Medium** | The fault tests still apply. A Class 2 supply can deliver up to 100 VA, and the input PTC trips at ~1 A. Limited-power status still has to be shown (C-S3). |
| **EMC: PLC line port emissions** | **High** | No harmonised standard gives PLC on non-mains wiring an allowance. EN 50561-1 covers only in-home mains PLC injected phase–neutral. The line port will likely be judged as a wired network port (EN 55032), and the Nessum signal sits inside the 0.15–30 MHz conducted range (C-E1). |
| EMC: 24 V input | Medium | Conducted emissions from the flyback, and surge on the input (C-E2, C-E3) |
| EMC: immunity | Medium | Conducted RF immunity is in-band for the PLC signal. Common-mode transients cross the isolation barriers into the USB ground (C-E5, C-E6). |
| **Cyber (EU CRA)** | **High** | The product has digital elements. Reporting obligations apply now; the essential requirements apply from 11 Dec 2027. There is no field update path for the Nessum firmware, and the network-key protection (M1/M2) is unresolved (C-Y1). |
| Paperwork | Low | RoHS, WEEE, REACH, DoC, labels, instructions: standard work (C-R1 to C-R6) |

**Changed in rev 0.6** as a result of this review:

- **D8 → SMCJ40CA** (1500 W) on the 24 V input (C-E3).
- **New L7** common-mode choke on J5 (C-E2).
- **L4 line common-mode choke fitted by default.** R94/R95 become the DNP bypass (C-E1).
- **U7 → USB2422-I/MJ** (industrial grade, C-S5). Rev 0.7 also replaced U1 (AX88772CLF →
  LAN9500Ai) for the −40…+70 °C rating.
- Supply source, ambient rating and label content defined (sheets 2 and 9, C-S1/C-S5/C-S8).

## Which rules apply

| Market | Regime | Applies? | Route for this board |
|---|---|---|---|
| US | **UL 60730-1** (6th ed., 2024) + **UL 60730-2-9** (temperature-sensing controls) | Yes, if the adapter is part of the thermostat control | Evaluate it with the thermostat. UL 873 excludes low-voltage thermostats on Class 2 circuits, so UL 60730 is the route. If the adapter is sold on its own as a network accessory, UL 62368-1 is the more natural standard (ES1, PS1 ≤ 15 W). |
| US | FCC Part 15 Subpart B | Yes | UL 60730 does not cover emissions. Class B unintentional radiator, SDoC. |
| EU | **EMC Directive 2014/30/EU** | Yes | Immunity: EN 60730-1 Annex ZD (as a control) or EN 55035 / EN 61000-6-1. Emission: EN 60730-1 clause 23; EN 55032 Class B is the closest product standard for its USB and network ports. **Agree the route with the lab.** If no harmonised standard covers the PLC line port, use EU-type examination by a Notified Body (Annex III). |
| EU | Low Voltage Directive 2014/35/EU | **No** | The LVD starts at 50 V AC / 75 V DC; this board is below it. |
| EU | General Product Safety Regulation (EU) 2023/988 | Yes, for consumer products below LVD voltages | Use EN 60730-1 (or EN 62368-1) as the state of the art for the risk assessment |
| EU | RoHS 2011/65/EU + (EU) 2015/863 | Yes (CE) | Supplier declarations for every BOM line |
| EU | WEEE 2012/19/EU | Yes | Crossed-out-bin mark, producer registration per member state |
| EU | REACH 1907/2006, Art. 33 | Yes | SVHC information from suppliers |
| EU | **Cyber Resilience Act (EU) 2024/2847** | **Yes** | Art. 14 reporting from **11 Sep 2026**; essential requirements and conformity assessment from **11 Dec 2027** |
| EU | Radio Equipment Directive 2014/53/EU | No (wired PLC only) | It does apply to a Matter thermostat with Thread or Wi-Fi, including the cyber delegated act (EN 18031) |
| EU | Ecodesign standby (EU) 2023/826 | Probably not | The board is not mains-connected; confirm against Annex I |

## Findings

Status: **OK** · **Applied** (changed in the design) · **Open** (needs a part choice,
layout or test) · **Risk** (may fail without further work).

### Safety: UL 60730-1 / EN 60730-1

| ID | Requirement | Status | Design today / action |
|---|---|---|---|
| C-S1 | Protection against electric shock | **OK, with a condition** | All circuits are SELV: 26.4 V rms / 37.3 V peak max on J5, ≤ 36 V DC, and 5 V USB. Class III control, no PE terminal. **Condition:** the supply must be a SELV source; in the US, a NEC Class 2 transformer (≤ 30 V rms, ≤ 100 VA). This is now stated on sheet 2 and must go into the installation instructions and on the label (C-S8). |
| C-S2 | Insulation between circuits | OK | Both sides of T1 and T2 are SELV, so only functional insulation is required. The ≥ 1.5 kVrms barriers (T1, T2, the slot) are an EMC and ground-loop choice, not a safety barrier. Keep them: they also carry the common-mode surge (C-E3). |
| C-S3 | Abnormal operation / fault tests (component shorts and opens, no fire, no hazard) | **Open** | **Host side:** U12 limits the energy, LM5180 hiccup current limit, ≤ 7 W max per its datasheet. **Field side:** limited only by the supply and F2. A Class 2 supply gives ≤ 100 VA, and a 0.5 A-hold PTC trips near 1 A, so ~26 W can flow until it trips. **Action:** size F2 so the field side meets the standard's limited/low-power criterion, or prove it by fault tests. Reference points: IEC 62368-1 PS1 is ≤ 15 W after 3 s; IEC 60335-1 defines a low-power circuit as ≤ 15 W after 5 s. Use a UL 1434-recognised PTC. Include C80 (electrolytic) and the bridge diodes in the fault list. |
| C-S4 | Materials: PWB and enclosure flammability | Open | PWB UL 796 recognised, V-0. The enclosure rating depends on the C-S3 outcome; V-0/V-1 is the safe default. |
| C-S5 | Heating test / declared ambient (Tmin/Tmax) | **Applied (rev 0.7)** | **Declared rating: −40…+70 °C.** The commercial-only AX88772CLF was replaced by the LAN9500Ai; every IC is now rated −40…+85 °C or wider (checked by the generator; REVIEW.md R-T1). Passives are X7R/X7S; C80 is a −55…+105 °C polymer. Verify with the heating test at +70 °C in the final enclosure: internal rise must stay ≤ 15 K. |
| C-S6 | Terminals for external conductors (clause 10) | Open | J2 and J5 are 5.08 mm pluggable blocks. Choose UL 1059 / IEC 60999 rated parts for the HVAC wire sizes in use (typically 18–22 AWG), with legible marking. Keep field-wiring terminals away from the USB connector. |
| C-S7 | Software class (Annex H) | **OK, with a condition** | No firmware of our own. The MLKHN2601DM firmware only communicates, so the adapter is **class A**, provided the thermostat never relies on it for safety: on loss of the link the thermostat must stay in a safe state. Record this in the control classification. |
| C-S8 | Marking and documentation (clause 7, Table 1) | **Applied (content)** | Label (sheet 9 note 6): 24 V~ 50/60 Hz / 24 V⎓, 2 W; Class III, SELV/Class 2 supply only; Tamb −40…+70 °C; software class A; model, serial, MAC; CE and WEEE marks; UL mark once listed. The full Table 1 declaration is still to be written: type of action, pollution degree 2, rated impulse voltage, purpose of control, EMC classes. |
| C-S9 | Creepage / clearance | OK | Functional insulation only (SELV, pollution degree 2). Normal PCB spacings suffice; keep the 2 mm barrier spacing from C-S2. |

### EMC: Directive 2014/30/EU (and UL 60730-1 Annex H immunity in the US)

| ID | Port / test | Status | Design today / action |
|---|---|---|---|
| **C-E1** | **Line port J2: conducted emissions** | **Risk (highest)** | **Problem:** EN 50561-1 applies only to PLC on the low-voltage mains, injected phase–neutral. The RS-485 pair and the 24 V cable are not mains. Under EN 55032 the line port is a **wired network port**. Its common-mode limits are measured through an ISN/AAN, and the cable's LCL turns part of the differential Nessum signal into common mode, inside the measured band. **Applied:** L4 CM choke fitted by default; keep the coupling balanced (C3 = C4, symmetric T1). **To do:** use the IC's band notching (amateur and broadcast bands); set the lowest TX power that keeps the link; run pre-compliance early on both media. If the limits cannot be met with a harmonised standard, use EU-type examination by a Notified Body (Annex III) with a technical construction file, as other wired-PLC-on-non-mains products have done. |
| **C-E2** | 24 V input J5: conducted emissions | **Applied / Open** | U12's switching noise flows in two paths. Differential mode is handled by L5/L6 with C80/C81. Common mode flows through T2's inter-winding capacitance into the host ground and back out through the USB cable. **Applied:** L7 CM choke; C85 (1 nF Y2, DNP) is the next knob. Which limits apply to J5 depends on the route: a 24 V AC port fed by a dedicated transformer is not an "AC mains port". The generic emission standard has DC power port limits; confirm the edition with the lab. |
| **C-E3** | Surge (IEC 61000-4-5) on J5 | **Applied** | **Line–line:** the 2 Ω generator drives most of the current into D8 once L5/L6 saturate (Isat 1 A). A 600 W SMBJ was marginal, so D8 is now an SMCJ40CA (1500 W). **Line–earth:** the field side floats, so the surge stresses T2 and C85. Specify T2's impulse withstand at or above the common-mode surge level. Levels depend on installation class and cable length (EN 60730-1 Table ZD.3 and its footnotes). *Generic:* ±0.5 kV on DC power ports when cables are > 30 m. |
| C-E3b | Surge on line port J2 | Open | D1 SMBJ40CA; D3 GDT (DNP) for outdoor runs. Signal-port surge uses a coupling network with higher source impedance, so D1 is adequate; T1 carries the common-mode stress. Confirm the level for indoor and outdoor runs (R-L6). |
| C-E4 | ESD (IEC 61000-4-2) | Open | USB: D2 next to J1; the shell goes to CHASSIS → R3 ∥ C5 → GND. J2: D1. J5: D8 behind the chokes; common-mode strikes cross the barrier. *Generic:* ±4 kV contact, ±8 kV air. The enclosure design decides the accessible points. |
| C-E5 | EFT/burst (IEC 61000-4-4) on J5, J2, USB | Open | Common-mode bursts couple across T1 and T2 into the host GND and can upset USB, causing re-enumeration. L4 and L7 (applied) help; C85 is the option. Criterion B (self-recovery) must hold: the host side must recover `eth2` and `/dev/nessum-mgmt` automatically (udev, already in place). |
| C-E6 | Conducted RF immunity (IEC 61000-4-6, 0.15–80 MHz) on J2 and J5 | **Risk** | The Nessum band (2–28 MHz) lies inside the test range, so throughput **will** drop at in-band frequencies. Define the performance criteria in the test plan before testing: link kept or recovered, the thermostat control function unaffected (C-S7). *Generic level:* 3 V. |
| C-E7 | Radiated emission and immunity | Open (layout) | Sources: USB HS, 24/25/31.25/50 MHz clocks, the flyback. Use a 4-layer board with a solid ground, short clock traces and series resistors (R55/R56 present). Long line and supply cables act as antennas, which C-E1/C-E2 cover. |
| C-E8 | Voltage dips and interruptions on the 24 V supply | OK | C80 holds ~64 mJ between 27 V and 12 V, about 30 ms at 2 W, so dips of a cycle or more are ridden through. Below that, U12's UVLO gives a clean restart. |

### Regulatory and documentation (CE, GPSR, US)

| ID | Item | Status | Action |
|---|---|---|---|
| C-R1 | EU Declaration of Conformity, technical file, CE mark | Open | **DoC:** EMC + RoHS now; CRA from Dec 2027. **Technical file:** schematics (this set), BOM, test reports, risk assessment, standards list. CE on the product or the packaging. |
| C-R2 | RoHS | Open | All parts chosen are RoHS versions. Collect supplier declarations for every BOM line; use a lead-free assembly. |
| C-R3 | WEEE | Open | Crossed-out-bin mark; producer registration in each country of sale |
| C-R4 | REACH | Open | SVHC statements from suppliers (Art. 33) |
| C-R5 | GPSR | Open | Risk assessment against EN 60730-1; manufacturer (and importer) name, postal address and contact on the product or packaging; instructions and safety information in the user's language |
| C-R6 | US: UL listing / recognition, FCC | Open | **UL:** listing with the thermostat (UL 60730-1 + 60730-2-9), or component recognition. **FCC:** Part 15B Class B SDoC and label text. |

### Cybersecurity: Cyber Resilience Act (EU) 2024/2847

| ID | Requirement | Status | Design today / action |
|---|---|---|---|
| **C-Y1** | Product with digital elements | **Risk** | The adapter has firmware (the MLKHN2601DM image in U10), a stored network key, and a USB management interface. **From 11 Sep 2026:** actively exploited vulnerabilities and severe incidents must be reported (Art. 14), including for units already on the market. **From 11 Dec 2027:** the essential requirements of Annex I and conformity assessment apply. |
| C-Y2 | Security updates for the support period | **Gap** | Today U10 can only be programmed through the J3 pads. Add a field update path for the Nessum firmware from the host: over the UART (CP2102N) or over `eth2`. That depends on what MegaChips supports, so it is new question **M10**. It must be authenticated, and it ties in with secure boot from M2. |
| C-Y3 | Confidentiality of stored data | **Open (= M1/M2)** | The network key must not be readable from U10, the UART, Ethernet or JTAG. M1/M2 are now legal requirements as well as design ones. J4 (JTAG) is DNP. |
| C-Y4 | Secure by default, minimal attack surface | Open | Lock the CP2102N customisation after factory programming if the device allows it (see Silicon Labs AN721). Writing the AX88772C EEPROM needs root on the host. The R22/R23 0 Ω links can cut host access to the Nessum UART (R-N1). |
| C-Y5 | Vulnerability handling, SBOM, support period | Open | Process work: an SBOM for the MegaChips firmware (from MegaChips), a published support period, and a contact for vulnerability reports |
| C-Y6 | Product class | Open | Check whether a PLC-to-Ethernet bridge counts as an Annex III "important product" (routers, modems, switches). If it does, conformity needs harmonised standards or a third party. |

## Pre-compliance test plan (outline)

| Port | Emission | Immunity |
|---|---|---|
| J2 line (RS-485 pair, 24 V cable) | Conducted, wired network port (C-E1) | Surge, EFT, conducted RF, ESD |
| J5 24 V AC/DC | Conducted, power port (C-E2) | Surge, EFT, conducted RF, dips/interruptions (C-E8) |
| USB (J1) | — (host-dependent) | ESD, EFT |
| Enclosure | Radiated 30 MHz–6 GHz | Radiated RF, ESD |

**Run each test on both media** (RS-485 pair; 24 V cable with J5 on the same pair),
with the link active and passing traffic (`iperf3`).

**Performance criteria to define first:** throughput floor, link recovery time, and no
effect on the thermostat control function.

## Next steps

1. **Lab kick-off:** fix the standard route for the PLC line port: EN 55032 wired network
   port, or Notified Body Annex III. Also fix the immunity levels and the EN 60730-1
   Annex ZD tables to use.
2. **MegaChips:** band notching and TX-power control (C-E1); firmware update path (M10,
   C-Y2); M1/M2 key protection (C-Y3); whether their reference design passed EN 55032 on
   any non-mains medium.
3. **Rev A:**
   - F2 sizing for limited power (C-S3) and terminal parts (C-S6);
   - T2 impulse withstand (C-E3);
   - layout for C-E7;
   - the Table 1 declaration (C-S8).
4. **Pre-compliance** on the eval set-up (REVIEW.md next steps) before layout freeze.

## Sources

- [IEC 60730-1 ed. 5.2 / 6.0 previews](https://www.vde-verlag.de/iec-normen/preview-pdf/info_iec60730-1{ed6.0}b.pdf): Annex H covers electronic controls.
- [EN 60730-1:2016 catalogue entry](https://standards.iteh.ai/catalog/standards/clc/09709e77-c40c-40aa-950d-28ddae4951cb/en-60730-1-2016): Annex ZD, EMC immunity tables ZD.3 (surge), ZD.4 (burst), ZD.7 (ESD).
- [UL 60730-1 Ed. 6 (2024)](https://webstore.ansi.org/standards/ul/ul60730ed2024).
- [Intertek, UL 60730-1 revision notes](https://cdn.intertek.com/www-intertek-com/dms-legacy/UL-60730-1-Rev-5-21-2014-and-8-3-2016-ED-10-19-2018.pdf).
- [UL 873 scope](https://www.shopulstandards.com/standards/fr/standard_873_12): excludes low-voltage thermostats on Class 2 circuits.
- [EN 50561-1 scope](https://standards.iteh.ai/catalog/standards/clc/4e0023ef-9771-4e41-bddf-7c7319565ec2/en-50561-1-2013) and [EN 50561-1 sample](https://cdn.standards.iteh.ai/samples/23145/f8853b1affec4c2c8c7a8bf0b69f18ad/SIST-EN-50561-1-2014.pdf): in-home PLC on the low-voltage mains, phase–neutral injection only.
- [Bel Fuse, EMC standards consolidation](https://www.belfuse.com/resource-library/blog/emc-standards-consolidation-like-it-or-not-it-is-happening-now): the "wired network port" in EN 55032.
- [EU Commission, Low Voltage Directive](https://single-market-economy.ec.europa.eu/sectors/electrical-and-electronic-engineering-industries-eei/low-voltage-directive-lvd_en): scope of 50–1000 V AC / 75–1500 V DC.
- [EU Commission, CRA reporting](https://digital-strategy.ec.europa.eu/en/policies/cra-reporting) and [Commission news, 11 Sep 2026](https://commission.europa.eu/news-and-media/news/safer-and-more-secure-digital-products-2026-09-11_en).
- [Software classes A/B/C](https://www.silabs.com/documents/public/application-notes/an1074-efm8-family-iec60730-library.pdf) (Silicon Labs AN1074), with room thermostats as class A.
- Component datasheets as listed in [REVIEW.md](REVIEW.md#how-it-was-checked); TI LM5180 SNVSB06D.
