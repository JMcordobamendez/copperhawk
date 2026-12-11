# Phase 2: Expert sources for the PCB layout review rule base

Prepared 2026-12-06. Every entry below names a source that was confirmed to exist, using a publisher page, ISBN record, library record or official YouTube upload. All summaries are paraphrased.

## Method and confidence scale

- **Videos:** For the main videos, the YouTube auto-captions were downloaded with `yt-dlp` and searched. The timestamps `[mm:ss]` come from those captions and may be off by about 5 s. Upload dates come from YouTube metadata.
  - One exception: the captions of `52fxuRGifLU` (Feranec + Hartley) look like a machine translation of a dubbed track. Its timestamps are reliable, but its wording is not exact.
- **Books:** No book body text was read. For books, only the table of contents (TOC) was verified, from publisher, library or review pages.
- **Confidence:**
  - **high:** the principle was seen stated in the source itself (video captions or article text).
  - **medium:** the source and its section were located, but the exact wording was not read. Examples: a TOC heading, or a review that describes the chapter.
  - **low:** the principle comes from secondary reports only.
- **Source type:** each source is tagged with one of these.
  - **[ACAD]** Academic publication (peer-reviewed paper, IEEE society publication)
  - **[BOOK]** Book by a recognised expert
  - **[PRAC]** Professional practice (talk, video, course, trade-journal column)
  - **[MFR]** Manufacturer note (only listed here as a pointer; covered in other phase-2 files)
- **"Check" column:** explains how a program could test the rule on a KiCad board. The term **reference change** means that a via moves a signal between layers whose nearest planes are different nets, or different plane layers that are not tied together right at the via.

---

## 1. Henry W. Ott

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [BOOK] | *Electromagnetic Compatibility Engineering* | Wiley, 2009, ISBN 978-0-470-18930-6. Revised and expanded successor to *Noise Reduction Techniques in Electronic Systems*. |
| | TOC items verified (Wiley TOC page and catalogue snippets) | Ch. 11 "Digital Circuit Power Distribution": Decoupling Capacitors, Effective Decoupling Strategies, Decoupling Capacitor Placement and Mounting. |
| | | Ch. 16 "PCB Layout and Stackup": General PCB Layout Considerations, PCB Layer Stackup. |
| | | Ch. 17 "Mixed-Signal PCB Layout": 17.1 Split Ground Planes, 17.2 Microstrip Ground Plane Current Distribution, 17.3 Analog and Digital Ground Pins, 17.4 When Should Split Ground Planes Be Used? |
| | | Appendix B: "The Ten Best Ways to Maximize the Emission from Your Product". This is an ironic checklist; its content was not read. |
| | Read in part (2026-12-09, owner's copy) | Power distribution and decoupling, common mode on cables, switching supplies, and RF and transient immunity. The schematic rules SCH-001 to SCH-005 of `kb/expert_rules.toml` are inspired by them, without page references. |
| [PRAC] | Ott's mixed-signal grounding / partitioning article (Henry Ott Consultants, about 2000–2003) | Only found through secondary copies (Scribd, an Autodesk summary). The exact title and venue were **not verified**. |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| O1 | Use one continuous ground plane. Partition the board into analog and digital areas instead of splitting the plane. | A split forces return current around the gap. This enlarges the loop, which increases radiation and coupling. | Ch. 17, 17.1–17.4; Ott mixed-signal article (secondary) | medium | Flag any GND zone that is split or has more than one island on a plane layer. |
| O2 | If a split exists, route signals only over the bridge. Never route them across the gap. | Same as O1. | Ch. 17 (17.1); article (secondary) | medium | Find tracks whose reference plane has a void or gap directly under them. |
| O3 | Connect a mixed-signal IC's AGND and DGND pins to the same (analog-side) ground, at the IC. | The digital return current stays local to the IC package. | 17.3 "Analog and Digital Ground Pins" | medium (heading only) | For each IC, all its GND-class pins should reach the same plane net with short connections. |
| O4 | Place and mount decoupling capacitors to minimise loop inductance. | Above the capacitor's self-resonance, its mounting inductance dominates its impedance. | Ch. 11, decoupling capacitor placement (read 2026-12-09) | high | Measure the distance between capacitor pad and IC pin, and between capacitor pad and its via. |
| O5 | Choose the stackup so that every signal layer is next to a plane, and so that power and ground planes are close together. | Close coupling contains the fields and gives low-inductance power delivery. | 16.4 | medium (heading only) | Check stackup: each copper signal layer has an adjacent plane layer; check the dielectric thicknesses. |

> Of Ott's body text only the parts listed above were read (2026-12-09); O4 is checked against the decoupling chapter. Chapters 16 and 17 were not read: keep O1, O2, O3 and O5 at **medium** until someone reads them.

---

## 2. Eric Bogatin

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [BOOK] | *Signal and Power Integrity — Simplified*, 3rd ed. | Prentice Hall/Pearson, 2018, ISBN 978-0-13-451341-6. The publisher is **Pearson, not Artech House**. |
| | Read (2026-12-09, owner's copy, 2nd ed., Prentice Hall, 2010, ISBN 978-0-13-234979-6) | Where it agrees with Ott it inspires the schematic rules SCH-003, SCH-004 and SCH-005 of `kb/expert_rules.toml`, without page references (`BOGATIN2010` in `kb/sources.toml`). |
| [BOOK] | *Bogatin's Practical Guide to Prototype Breadboard and PCB Design* | Artech House, 2021. ISBN 978-1-63081-848-7 (ebook) and 978-1-63081-962-0 (hardcover, 2022). |
| [PRAC] | "Bogatin's Rules of Thumb" column, EDN, #0–#32 | Index: colorado.edu/faculty/bogatin/rules-thumb. Most relevant here: #7 "Total inductance in the return path", #15 "Estimating wire & loop inductance", #20 "How far is far enough? Signal line spacing for acceptable near end crosstalk", #21 "How to engineer acceptable far-end crosstalk", #24 "When to worry about trace corners" (4 Feb 2015), #30 "What is the resonant frequency of a cavity?". |
| [PRAC] | "A Design Rule Check List" | Signal Integrity Journal, 12 Feb 2018 |
| [PRAC] | "Ground Rules for Grounding" | SIJ, 9 Aug 2017. Reports on Todd Hubing's 2017 IEEE EMC Symposium lecture. |
| [PRAC] | "Worst Design Practices for Controlling EMC Problems" | SIJ, 29 Dec 2020. Reprints a list compiled by Todd Hubing. |
| [PRAC] | "Target Impedance Is Not Enough" (L. Smith, S. Sandler, E. Bogatin) | SIJ, 16 Jan 2019 |
| [PRAC] | Videos with Robert Feranec (YouTube @robertferanec) | "What Every PCB Designer Should Know - Return Current Path" `icRzEZF3eZo` (2020-10-01) |
| | | "Do You Really Need Power Planes? Are you sure?" `kdCJxdR7L_I` (2022-08-24) |
| | | "What Decoupling Capacitor Value To Use And Where To Place Them" `ARwBwHZESOY` (2023-02-24) |
| | | "Very Important For PCB Layout: Crossing planes explained" `LdEHJXs5xpw` (2023-05-16) |
| | | "Do You Know How Signal Travels Through a VIA?" `2UKfWowTvOs` (2023-05-03) |
| | | "What Every PCB Designer Should Know - Crosstalk Explained" `EF7SxgcDfCo` (2021-01-21) |
| | | "Shall We Use a Ferrite Bead in Power Rail or Not?" `HaLMjVkKYMw`: content **not checked** |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| B1 | Keep the return plane continuous under every signal. Do not route over gaps. | At a gap, the return current spreads into a slot-line mode. That mode couples noise into every trace that crosses the same gap, even ones several traces away. | `LdEHJXs5xpw` [2:11]–[5:33] | high | Project each track onto its reference plane and flag any void, slot or gap it crosses. |
| B2 | A capacitor across a gap is only a partial fix. It stops behaving as a capacitor above roughly 10 MHz, because its via and pad loop inductance takes over. A same-voltage gap should not exist at all; make the plane continuous. | The capacitor's loop inductance sets its impedance above that frequency. | `LdEHJXs5xpw` [8:51]–[11:35] | high | Do not treat stitching capacitors as clearing a B1 violation. Downgrade the finding to a warning at most. |
| B3 | On a 4-layer board without high-current needs, prefer **SIG-GND-GND-SIG**. Both planes are then ground, so a return via can short them right at each signal via. | The return current must cross the L2–L3 cavity. A ground-to-ground via is a short; a power-ground cavity is an impedance, and noise injected there couples via-to-via. | `2UKfWowTvOs` [9:53]–[10:26]; `kdCJxdR7L_I` chapter "SGGS vs SGPS" [10:31] | high | Read the stackup. If both inner planes are GND, mark it preferred. If one is power, raise the bar for B4 and B6. |
| B4 | When a signal via changes reference plane, place a return (GND) via next to it. One via is the most important step, and closer is better. A distant via is still better than none. | Gives the return current a low-impedance path between the planes. This reduces cavity voltage and via-to-via crosstalk. | `2UKfWowTvOs` [6:02], [10:59]–[12:05] | high | For every signal via with a reference change, find the nearest GND via. Report the distance; the threshold is a project setting (see synthesis). |
| B5 | Planes are not needed to distribute power below about 10 A. A trace about 100 mil wide carries 10 A; for 3 A, about 20 mil is enough. | DC resistance and temperature rise are the only reasons for wide copper. | `kdCJxdR7L_I` [2:52]–[3:25], [22:22] | high | Do not flag "no power plane" as an error. Check power trace width against current instead. |
| B6 | If you do use a power plane, put it next to GND with a dielectric as thin as possible. A third way to lower the cavity impedance is a low-inductance capacitor between the planes. | Cavity impedance falls with plane spacing. | `kdCJxdR7L_I` [23:28]–[24:00], [26:11] | high | Read the power-plane to GND-plane dielectric thickness from the stackup and flag it when thick. |
| B7 | The DC voltage of a reference plane does not matter. What matters is that it is continuous under the signal, with no gap or split. | Return current flows through the plane's impedance whatever its DC level. | `kdCJxdR7L_I` [14:33]–[15:06], [25:06] | high | Treat a power-plane reference like a ground reference for B1. Also flag signals whose power reference changes net (split) under them. |
| B8 | Decoupling: what matters first is low **loop inductance**: small body (0402), close to the power pins, short and wide connections. Above a threshold, the capacitance value barely affects switching noise. Bulk capacitance handles slow droop. | The capacitor's impedance during the switching edge is set by its inductance. | `ARwBwHZESOY` [46:31]–[48:43], [54:16]–[54:49] | high | Measure the length from each decoupling capacitor pad to its IC pin and to its vias. Report the package size. |
| B9 | Placing the decoupling capacitor on the bottom side under the IC can be better or worse than the top side. It depends on the loop inductance of each path. Capacitors in parallel help. | Loop inductance falls roughly as 1/N when loops are not coupled (but see A3). | `ARwBwHZESOY` [47:37]–[48:43] | high | Do not hard-code "top side only". Compare the path lengths instead. |
| B10 | Far-end crosstalk scales with coupled length divided by rise time. Its coefficient depends on spacing in line widths and on the dielectric. Estimate it with numbers, not with a fixed 3W rule. | Mutual capacitance and inductance between the lines. | `EF7SxgcDfCo` [46:52]–[47:57]; EDN RoT #20, #21 (titles only) | high (video) / medium (RoT) | Report the parallel run length of aggressor/victim pairs together with their spacing and the height to the plane. |
| B11 | A 90° corner matters only when the trace width in mils exceeds about 5× the rise time in ps. Example: with a 10 ps edge, only traces wider than about 50 mil are affected. | The corner adds excess capacitance, about 2 fF per mil of width. | EDN RoT #24 (2015-02-04) | high | **Do not** flag 90° corners for signal-integrity reasons. Acid traps are a fab/DFM matter, outside this rule set. |
| B12 | DRC checklist items: decoupling capacitors close to power pins; no floating metal islands from copper fills; no nets crossing gaps in the reference plane; enough GND vias along guard traces; coupled length within limits for the spacing; flag too many via transitions; trace width matches current. Bogatin himself calls the "decap order" rule misleading. | — | "A Design Rule Check List", SIJ 2018 | high | Direct inputs for rules. Skip "decap order". |
| B13 | Stitch plane-pair cavities with at least about 6 vias per wavelength at the signal bandwidth. | Keeps cavity resonances above the signal bandwidth. | `kdCJxdR7L_I` [35:29] (Bogatin cites his PI book with L. Smith) | medium (auto-caption) | Check GND-via density and the largest gap between stitching vias. |

---

## 3. Rick Hartley

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [PRAC] | "[LIVE] How to Achieve Proper Grounding - Rick Hartley - Expert Live Training (US)" | Altium Academy live session, YouTube `ySuUZEjARPY` (https://www.youtube.com/live/ySuUZEjARPY), 2019-11-11, 2 h 19 min. Altium page: resources.altium.com/p/us-how-to-achieve-proper-grounding-rick-hartley-expert-live-training. Phil's Lab recommends this talk at `QAOEtfvCaMw` [19:51]. |
| [PRAC] | "How to Decide on Your PCB Layer Ordering, Pouring and Stackup (with Rick Hartley)" | Feranec channel, `52fxuRGifLU`, 2021-03-04, 1 h 16 min. Captions are machine-translated (see Method). |
| [PRAC] | "PCB Stackup Explained - What layer ordering is good or bad and why" | Feranec highlight cut, `60RxCiZuD9E`, 2022-05-10 |
| [PRAC] | "Ground in PCB Layout - Separate or Not Separate? (with Rick Hartley)" | Feranec, `vALt6Sd9vlY`, 2021-01-14, 1 h 03 min. |
| [PRAC] | "Where To Connect The Shield of a Cable? Explained" | Feranec, `F9tB6JtG7oQ`. Not reviewed. |
| [PRAC] | Altium podcast "PCB Stack-up Design Best Practices with Rick Hartley" | Exists on resources.altium.com; not reviewed. |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| H1 | "Ground" is not a sink for noise. Signal energy travels in the dielectric between a trace and its reference, and the plane is a return or reference path. | The fields are bounded by the trace and its nearest plane. | `ySuUZEjARPY` [8:58]–[9:33], [13:54], [21:12] | high | This is the framing for the whole rule base. Rules should be about reference continuity, not about connecting to "ground". |
| H2 | **Never route across splits in ground planes.** A trace over a slot measured 20–30 dB worse in emissions than over a solid plane. Hartley cites Dr. Wu's experiment. | At the slot, the return current has nowhere to go. It spreads along the slot and couples through displacement current. | `ySuUZEjARPY` [41:59]–[44:52] | high | Same check as B1. |
| H3 | Do not split analog and digital ground. Group components by function and keep each route inside its own section. A split is only needed when the analog signals are well below 20 kHz (audio range). Physical separation of about 20× the signal-to-plane dielectric height gives enough isolation. | Fields from a trace bloom to only a few dielectric heights. | `ySuUZEjARPY` [70:21], [73:05]–[75:19] | high | Flag any GND split. Optionally define functional areas and check that traces stay inside them. |
| H4 | If a noisy area must be isolated, split the **power** plane only and keep the ground continuous. | Noise travels in the cavity between the planes. Breaking either plane stops it, and a continuous ground keeps the signals referenced. | `ySuUZEjARPY` [77:34]–[78:06] | high | If a split is present, check that it is in the power net and not in GND. |
| H5 | Crossing a split **power** plane is tolerable only if power and ground are about 8 mil apart or less. On a typical 4-layer board, L2–L3 is 30–40 mil. Hartley cites a Dr. Bruce Archambeault study on this: crossing was 20–40 dB worse, and stitching capacitors helped only below about 100–200 MHz. | Return current must cross through the cavity's capacitance. A thick core means high impedance. | `ySuUZEjARPY` [78:38]–[83:36] | high (Hartley); Archambeault study cited only by Hartley | If a track's reference is a power plane with a split, use the stackup spacing. Above 8 mil, report an error. |
| H6 | Decoupling capacitor vias get low inductance by sitting **close together**, at the side of the pad or in the pad. Larger vias do not help. | Loop inductance depends on loop area (proximity), not on conductor size. | `ySuUZEjARPY` [30:23] | high | Measure the distance between the capacitor's power via and GND via, and from each via to its pad. |
| H7 | A standard 4-layer board has thin L1–L2 and L3–L4 dielectrics (8–14 mil) and a thick L2–L3 core (30–40 mil). So power and ground on L2/L3 is a compromise, and "there is no great 4-layer stackup". | Widely spaced planes give poor interplane capacitance and a high-impedance return path. | `ySuUZEjARPY` [49:47]–[50:22]; `60RxCiZuD9E` [7:09] | high | Read the stackup and report the L2–L3 thickness. |
| H8 | Put a GND via next to each signal via that changes between layers referencing different planes. In dense via fields, Hartley accepts one GND via in the middle plus some around the perimeter. | Without one, the fields spread into the cavity and couple between transmission lines. | `52fxuRGifLU` [17:11]–[18:14] | high (translated captions) | Same check as B4. Allow shared return vias for clusters. |
| H9 | Power and ground planes act as a useful high-frequency capacitor only when they are no more than about 0.2–0.25 mm (8–10 mil) apart. Above about 200–300 MHz, discrete capacitors behave like inductors. | Plane-pair capacitance rises and inductance falls as the spacing shrinks. | `52fxuRGifLU` [19:50]–[20:21], [27:19] | high (translated) | Stackup check: power-to-GND plane spacing. |
| H10 | Alternative for low-density 4-layer boards: GND pour on L1 and L4, with signals and power pours on L2/L3 overlapping so they can be tied with vias. In one product this gave a 15 dB EMI improvement. The outer ground pours act as a reference, not a shield. | Every signal and power pour then references ground. | `60RxCiZuD9E` [2:46]–[6:36] | high | Informational only. Not feasible on a dense 36×36 mm board. |
| H11 | Keep ICs that drive connectors close to those connectors. Keep each route confined to its own section. | This limits the common-mode energy that reaches cables, which would otherwise act as antennas. | `ySuUZEjARPY` [72:33] | high | Measure the distance from the driver IC to the connector for USB, SD and other off-board nets. |
| H12 | An outer plane tied to chassis instead of circuit ground made EMI worse. Reconnecting it to circuit ground fixed it. Pours used as reference must be on the circuit's return net. | Return current needs a low-impedance path back to its driver. | `ySuUZEjARPY` [55:50]–[57:31] | high | Flag pours or planes next to signal layers whose net is not the circuit GND. |
| H14 | Hartley says he has never needed an analog/digital ground split since 1977, and has removed "a couple dozen" splits to fix EMI. The fix is distance: about 20× the L1–L2 height between analog and digital components, with one ground. If a split is unavoidable, join it where analog and digital communicate (the converter or MCU), and never route across it. Put audio-band analog on the **same** side as digital, far away, in a corner where no other return currents flow. | Low-frequency (< ~20 kHz) return current spreads through all parallel paths. Above that, it stays under its signal. | `vALt6Sd9vlY` [2:19]–[3:59], [5:06], [15:34], [19:56]–[21:34] | high | Same check as H3. Optionally check that analog components sit in a board region that no other net's return path crosses. |
| H13 | 90° corners and short gaps are real but tiny discontinuities, negligible at normal speeds. | The discontinuity is electrically short. | `52fxuRGifLU` [24:35] | high (translated) | Supports myth M3. |

---

## 4. Steve Sandler

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [BOOK] | Steven M. Sandler, *Power Integrity: Measuring, Optimizing, and Troubleshooting Power Related Parameters in Electronics Systems* | McGraw-Hill, 2014, ISBN 978-0-07-183099-7. Reissued by Faraday Press, 2023, ISBN 978-1-960405-06-7. TOC not reviewed. |
| [PRAC] | "Target Impedance Is Not Enough" (Smith, Sandler, Bogatin) | SIJ, 16 Jan 2019 |
| [PRAC] | Sandler, PDN "flat impedance" article | How2Power, 2017. Located through search, not read. |
| [PRAC] | Picotest/OMICRON Lab webinar "Flat Impedance" | 2015. Located through search, not read. |
| [PRAC] | "Thinking to Simulate Your PCB Layout? This May Help ... (with Steve Sandler)" | Feranec, `vzqZm2IFn6Y`, 2020-11-05 |
| [PRAC] | "Do you need thick copper layers in PCB for high currents? Are you sure?" | Feranec, `WdlN8bHw-w0`, 2022-05-12. Captions not obtained. |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| S1 | Aim for a flat PDN impedance below the target impedance. Impedance peaks form at boundaries such as VRM/bulk, bulk/MLCC and package/die, and each peak behaves like a parallel RLC. Meeting the target impedance alone does not guarantee robustness, because several peaks can be excited in sequence. | Resonant build-up under repetitive load current. | "Target Impedance Is Not Enough", SIJ 2019 | high | Mostly schematic-level: check the variety of capacitor values and ESR, and flag a ferrite + MLCC resonance on supply rails. Little can be checked on the layout. |
| S2 | Plane pairs and vias form cavities with their own resonances, for example about 12.6 MHz and 291 MHz with Q around 45–48 on the example board. Noise can come from the stackup itself, not only from the circuit. | Cavity modes are set by the plane dimensions and the via placement. | `vzqZm2IFn6Y` [11:47]–[17:57] | high | Indirect: stitching-via density (B13). |
| S3 | Strong position against ferrite beads on power rails, attributed to Sandler and Lee Ritchey. | Bead inductance plus MLCC form a high-Q resonance. | Secondary only: an Altium podcast summary | low | Do not enforce. See disagreement D5. |

> Sandler's work is mostly about measurement and PDN design. Few of his rules can be checked on a 2-layer or 4-layer KiCad layout.

---

## 5. Bruce Archambeault

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [BOOK] | B. R. Archambeault, with J. Drewniak, *PCB Design for Real-World EMI Control* | Kluwer/Springer, 2002, ISBN 978-1-4020-7130-0. Softcover 2003, ISBN 978-1-4757-3642-7. DOI 10.1007/978-1-4757-3640-3. |
| | Chapters (from the IEEE EMC Society book review by M. Steffka) | 1 Introduction; 2 EMC fundamentals; 3 What is inductance?; 4 **The Ground Myth**; 5 Return current design; 6 Controlling EMI sources: intentional signals; 7 Controlling EMI sources: unintentional signals; 8 **Decoupling power/ground planes**; 9 EMC filter design; 10 Using SI tools for EMC; 11 PCB layout (incl. layer allocation); 12 Shielding/apertures; 13 What to do if a product fails. |
| [ACAD] | B. Archambeault, J. Kim, S. Connor, J. Fan, "Multiple Decoupling Capacitors in Printed Circuit Boards" | Design Tips, IEEE EMC Society Newsletter, Winter 2010. Text read. |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| A1 | Think in terms of return current, not "ground". Some common reference-plane practices unknowingly reroute return current. | The return current takes the path of lowest impedance. | Book ch. 4–5, as described in the IEEE review | medium | Framing (same as H1). |
| A2 | The rule of adding many 0.1 µF capacitors is misleading. In the worst case it is worse than no decoupling at all. | Inductance and anti-resonances dominate, not the capacitance value. | Book ch. 8, as described in the IEEE review | medium | Do not count capacitors. Evaluate their mounting instead (B8, H6). |
| A3 | Typical mounting inductance is 2–3 nH, even for 0402, and depends on how deep the planes are in the stackup. Two capacitors close to each other do **not** halve the effective inductance, because mutual inductance links them. | Mutual coupling between nearby via loops. | IEEE EMC Soc. Newsletter, Winter 2010 Design Tips | high | Report the plane depth under each decoupling capacitor (the distance to its plane pair). Do not credit 1/N for clustered capacitors. |
| A4 | Crossing a split power plane over a thick 4-layer core is 20–40 dB worse. Stitching capacitors help only at low frequency. | Same as H5. | Reported by Hartley (`ySuUZEjARPY` [80:15]–[83:36]). The original study was not located. | low–medium | Same check as H5. |
| A5 | The 20-H rule (pulling the power plane back 20× its spacing from the ground plane edge). Archambeault is widely credited with showing it does not work. | — | **Not verified** in Archambeault's own text. Hubing lists it as a worst practice; see M4. | low | Do not enforce the 20-H rule. |

---

## 6. Howard Johnson

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [BOOK] | H. W. Johnson and M. Graham, *High-Speed Digital Design: A Handbook of Black Magic* | Prentice Hall, 1993, ISBN 0-13-395724-1 (9780133957242). sigcon.com/books/bookHSDD.html |
| | Relevant TOC (klabs.org detailed contents) | Ch. 5 "Ground Planes and Layer Stacking": "High-Speed Current Follows the Path of Least Inductance", "Crosstalk in Solid / Slotted / Cross-Hatched Ground Planes", "Guard Traces", "How to Stack Printed Circuit Board Layers". |
| | | Ch. 7 "Vias": "Inductance of Vias", "Return Current and Its Relation to Vias". |
| | | Ch. 8 "Power Systems": "Choosing a Bypass Capacitor". |
| | | Ch. 12 "Clock Oscillators": "Clock Jitter". |
| [BOOK] | H. W. Johnson and M. Graham, *High-Speed Signal Propagation: Advanced Black Magic* | Prentice Hall, 2003, ISBN 978-0-13-084408-8. TOC not reviewed. |
| [PRAC] | H. Johnson, "Who's Afraid of the Big, Bad Bend?" | EDN, 11 May 2000. Seen only as a full reproduction on the si-list mailing list. |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| J1 | High-speed return current follows the path of least inductance, which is directly under the trace. | Inductance is lowest when the outgoing and return currents are as close as possible. | HSDD ch. 5 heading | medium | Basis for B1, H2 and O2. |
| J2 | Slotted and cross-hatched ground planes increase crosstalk compared with solid planes. | Currents divert around the openings in the plane. | HSDD ch. 5 headings | medium | Flag hatched GND zones and slots under signals. |
| J3 | Return current at vias must be managed. | Same as B4. | HSDD ch. 7 heading | medium | Same check as B4. |
| J4 | Right-angle bends are electrically transparent for ordinary digital traces, up to about 2 Gb/s. | The added corner capacitance is negligible. | EDN 2000 (via si-list) | medium | Supports myth M3. |

---

## 7. Robert Feranec (FEDEVEL Academy / YouTube)

### Confirmed works

| Type | Work | Details |
|---|---|---|
| [PRAC] | YouTube channel @robertferanec | 564 uploads listed. Courses at fedevel.com/courses and fedevel.com/academy; the links appear in video descriptions. Course content was not reviewed. |
| [PRAC] | Interviews | With Bogatin (§2), Hartley (§3), Sandler (§4), and with Hans Rosenberg: "Examples of BAD Ground in PCB Layout And How to Fix It" `2oA4X3OTz0M`, 2024-12-16. |
| [PRAC] | Own videos | "How GND VIAs Improve Your PCB Layout" `nPx2iqmVAHY` (2020-10-15) |
| | | "How to choose PCB stackup?" `Lqc1jmbSxnE` (2024-10-09) |
| | | Not reviewed (captions blocked): "Does Return Current Flow Under Signals?" `4nEd1jTTIUQ`, "What is The Best VIA Placement for Decoupling Capacitors?" `XumNc480qYo`, "Position of PWR and GND Planes in Your PCB Stackup Makes a Big Difference" `ELe1RNa-WC4` |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| F1 | Put a stitching GND via near the point where a signal changes reference planes. In simulation, moving the via away let the return current spread across the plane. Several or many vias improve it further. | The return current takes the nearest inter-plane path. | `nPx2iqmVAHY` [7:26]–[11:25], [14:20]–[16:42] | high | Same check as B4. |
| F2 | No stitching via is needed when the reference plane does not change, for example L1 to L3 with both referenced to L2. | The same plane serves as the return on both sides of the via. | `nPx2iqmVAHY` [11:25]–[12:34] | high | Rule B4 must compute the reference plane per layer and not fire on every via. |
| F3 | On small boards, the GND vias of decoupling capacitors often provide incidental return paths. | Any nearby GND–GND via shortens the return path. | `nPx2iqmVAHY` [17:21]; `kdCJxdR7L_I` [33:17] | high | Count any GND via within the threshold distance, not just ones labelled "stitching". |
| F4 | A reference plane closer to the trace means smaller fields and less crosstalk. Choose a stackup with thin L1–L2 and L3–L4 dielectrics. | Field extent scales with the height above the plane. | `Lqc1jmbSxnE` [1:43]–[3:20] | high | Read the stackup: outer prepreg thickness. |
| F5 | (Hans Rosenberg, guest) Three ground rules: (1) a full ground plane; (2) **each ground pin, capacitor and connector ground gets its own via**; (3) stitch floating planes and pours often enough. A shared GND via for three IC ground pins degraded radio sensitivity. | A shared via has common inductance, which creates ground-bounce coupling. Unstitched copper resonates. | `2oA4X3OTz0M` [44:23]–[45:34], [49:54]–[50:28] | high | Flag a GND via shared by several pads of different functional blocks. Flag poorly stitched or floating copper. |
| F6 | (Rosenberg) Stitching-via spacing of λ/4 or less at the maximum frequency, with extra margin for digital harmonics. Grounded copper fill must be well stitched; floating fill is worse than none. | Spacing below the slot or cavity resonance. | `2oA4X3OTz0M` [21:38]–[22:13], [25:01]–[25:35] | high | Maximum distance between stitching vias in each GND pour; floating-island check. |

---

## 8. Phil's Lab (Philip Salmony)

### Confirmed works

All on YouTube @PhilsLab.

| Type | Work | Details |
|---|---|---|
| [PRAC] | "PCB Stack-Up and Build-Up - Phil's Lab #56" | `QAOEtfvCaMw`, 2022-04-12 |
| [PRAC] | "Switching Regulator PCB Design - Phil's Lab #60" | `AmfLhT5SntE`, 2022-05-21 |
| [PRAC] | "KiCad 6 STM32 PCB Design Full Tutorial - Phil's Lab #65" | `aVUqaB0IMh4`, 2022-07-05. 2-layer example. |
| [PRAC] | "(Sponsored) Design Review (Buck + STM32 + Peripherals) - Phil's Lab #81" | `eZnyBt2LVoc`, 2022-10-29. Reviews a TPS54331 non-synchronous buck, the same topology as TPS54360B. |
| [PRAC] | "(Sponsored) Mixed-Signal Hardware/PCB Design Tips - Phil's Lab #88" | `v6fTa6LRJLI`, 2022-12-22 |
| [PRAC] | "PCB Design Final Touches (Tips & Checklist) - Phil's Lab #131" | `g4m91gv-4oQ`, 2024-02-18 |
| [PRAC] | "2-Layer PCB Design Tips - Phil's Lab #137" | `M6_an34wQJk` |
| [PRAC] | "PCB Crosstalk Basics - Phil's Lab #156" | `lLknjLemY-M`, 2025-05-12 |
| [PRAC] | Udemy course "KiCad V6 and STM32 Hardware Design" | Announced in video #47; course content not reviewed. |

### Principles

| # | Principle | Physical mechanism | Where stated | Conf. | Check |
|---|---|---|---|---|---|
| P1 | The common 4-layer SIG-GND-PWR-SIG stackup on a 1.6 mm board is weak: the thick core gives almost no interplane capacitance, L4 references power, and power splits become islands under L4 signals. Prefer SIG-GND-GND-SIG and route power on the signal layers. | Close coupling everywhere; ground references on both sides. | `QAOEtfvCaMw` [14:34]–[16:47] | high | Stackup check. Agrees with B3. |
| P2 | Golden rule: every signal **or power** layer has a closely coupled ground layer next to it. | Prevents fields from spreading. | `QAOEtfvCaMw` [13:30], [18:25] | high | Stackup adjacency check. |
| P3 | Place a transfer (return) via close to the signal via whenever the reference plane changes. Higher bandwidth requires it closer. Also stitch ground planes together. | Same as B4. | `QAOEtfvCaMw` [16:47]–[17:53]; `g4m91gv-4oQ` #9 [14:48]–[16:15] | high | Same check as B4. |
| P4 | Decoupling capacitors come first in placement: close to the pin (about 2 mm in the example) and oriented so the supply and GND connections leave straight out, which minimises the current loop. Small capacitors go closest; bulk capacitors can be further away. Decoupling traces should be as wide as the pads. | Loop inductance. | `aVUqaB0IMh4` [58:50]–[60:00], [62:02], [82:37] | high | Per-capacitor distance and orientation (does the GND pad face the IC GND path?), plus trace width. |
| P5 | Crystal: place it close to the MCU (less critical than the decoupling capacitors) with its load capacitors in line with the traces. Route OSC_IN and OSC_OUT apart from each other. | Stray capacitance and coupling into a high-impedance node. | `aVUqaB0IMh4` [60:27]–[61:31], [83:08]–[83:41] | high | Crystal-to-MCU distance and HSE trace length. Check that no other net runs between or under the crystal traces. |
| P6 | Mixed-signal: do not split ground unless you know exactly why. Keep solid GND planes, partition the areas, keep traces away from plane voids, and keep dielectrics thin. Fence the domain boundary with vias at λ/10 or less, and filter GPIOs that cross it (RC or pi filter). | Field containment. | `v6fTa6LRJLI` [3:50]–[6:03], [8:48]–[11:29] | high | GND split check; void-proximity check. |
| P7 | Stitch copper pours at regular intervals related to the maximum frequency. Remove copper slivers with no nearby stitching via. | Unstitched pours resonate and act as antennas. | `g4m91gv-4oQ` #4–#5 [7:04]–[8:43] | high | Floating or poorly stitched copper check (same as F5, F6). |
| P8 | Buck regulator: identify the loops. The critical loops, power-switch loop and rectifier loop, are laid out first and kept as small as possible. The input capacitor goes very close to the switch, and the switch-node copper is minimal. High-current and high-frequency parts sit on the same side as the controller, with no vias in those loops. The feedback trace stays away from the inductor and switch node. A solid ground plane sits directly underneath. | Loops with high dI/dt radiate and couple magnetically. A large switch node couples capacitively (dV/dt). | `AmfLhT5SntE` [5:26]–[8:43] | high | Input-capacitor-to-VIN/GND-pin distance, switch-node copper area, vias in the hot loop, FB trace length and its distance to SW and the inductor, GND plane under the regulator. |
| P9 | In the TPS54331 review: minimise the PH (switch node) area and its distance to the inductor. Tie the input capacitor ground directly to the IC GND pin with vias. Put the feedback divider right next to the VSENSE pin and keep VSENSE short and thin. Take the output sense point after the output capacitors. | Same as P8. VSENSE is a high-impedance node. | `eZnyBt2LVoc` [17:25]–[19:06] | high | Same as P8, plus divider-to-VSENSE distance. |
| P10 | Crosstalk depends on spacing, height to the plane, rise time and parallel length. In the example, the critical parallel length was only about 8 mm. Moving the reference plane closer and routing adjacent signal layers orthogonally both reduce it. | Mutual capacitance and inductance. | `lLknjLemY-M` [11:26]–[13:02], [28:50] | high | Parallel-run report (same as B10). Broadside-coupled parallel tracks on adjacent layers. |

---

## 9. Synthesis for the rule base

### 9.1 Consensus rules (3 or more independent experts; safe to enforce)

| Rule | Experts | Check on the KiCad board |
|---|---|---|
| R1. A continuous reference plane under every signal: no routing across gaps, slots or splits. | Bogatin B1, Hartley H2, Ott O2, Johnson J2, Phil P6, Rosenberg F5 | Project each track onto the adjacent plane layer and flag crossings of voids, slots, splits or zone edges. Via antipads that merge into slots count as crossings. |
| R2. A return (GND) via near each signal via that changes reference plane; not needed when the reference stays the same. | Bogatin B4, Hartley H8, Feranec F1/F2, Phil P3, Johnson J3 | Compute the reference plane per layer from the stackup. Then measure the distance to the nearest GND via. Severity scales with distance; **the threshold is not given by any of these sources**, so make it a setting (e.g. ≤ 1–2 mm as a project default, not a claim from them). |
| R3. Decoupling capacitors placed and connected for minimum loop inductance: short, wide connections, vias close to the pads and to each other, smallest practical package. | Bogatin B8, Hartley H6, Ott O4, Archambeault A3, Phil P4 | Report capacitor-to-pin path length, pad-to-via length and power-via to GND-via spacing. Do not judge by capacitor count or value (A2). |
| R4. Do not split GND between analog and digital. Partition by function instead. | Hartley H3/H14, Ott O1, Phil P6, Rosenberg F5, Hubing (via Bogatin SIJ 2020) | Flag GND islands or splits. If a split is intentional, require R1 to pass. |
| R5. Every signal or power layer has an adjacent, closely coupled ground plane. Thin dielectrics to the planes. | Phil P2, Feranec F4, Ott O5, Hartley H7 | Stackup check. |
| R6. Copper pours must be on GND and well stitched. No floating copper. | Bogatin B12, Rosenberg F5/F6, Phil P7 | Find zone islands with no via, or with a stitching pitch above the setting (λ/10–λ/4 at f_max per Phil and Rosenberg). |
| R7. Switching regulator: the hot loop (input capacitor, switch, diode) is smallest, the switch node is minimal, there are no vias in the hot loop, the FB trace is short and kept away from SW and the inductor, and a solid GND sits underneath. | Phil P8/P9. Only one expert here, but it matches the TPS54360B datasheet layout section ([MFR], covered elsewhere). | Geometry checks from P8/P9. |

### 9.2 Disagreements and nuances (do not enforce one side)

- **D1. 4-layer stackup choice.**
  - Bogatin (B3) and Phil (P1) prefer **SIG-GND-GND-SIG** with power routed, when current is below about 10 A.
  - Hartley (H7, H10) says no 4-layer stackup is great. SIG-GND-PWR-SIG is a compromise because of the thick core, and he prefers GND-outer variants for low-density boards.
  - Feranec's "Position of PWR and GND planes" video was not reviewed.
  - Rule: SGGS gets an "info: preferred" note. SGPS gets a warning only when signals change between L1 and L4 without a nearby decoupling capacitor or return path, or when they cross power splits.
- **D2. Stitching capacitors across plane gaps.**
  - Common practice adds them.
  - Bogatin (B2, about 10 MHz) and Hartley/Archambeault (H5, A4, effective below about 100–200 MHz only) say they are a partial fix.
  - Rule: they never clear R1. At most they downgrade it to a warning for slow nets.
- **D3. Top-side vs bottom-side decoupling.** Bogatin (B9) says it depends on the loop. Phil puts them on the same side as the IC. Rule: compare loop lengths; do not apply a side rule.
- **D4. Parallel decoupling capacitors.** Bogatin (B9) gives roughly 1/N in parallel. Archambeault (A3) shows that closely spaced capacitors do not reduce inductance much, because of mutual coupling. Rule: do not credit capacitors that sit together as a full 1/N.
- **D5. Ferrite beads on supply rails.**
  - Phil uses a ferrite pi filter for STM32 VDDA (`aVUqaB0IMh4` [62:35]).
  - Sandler's opposition (S3) is secondary only.
  - Bogatin has a video on the topic that was not reviewed.
  - Rule: do not flag beads. At most, give an info note on possible bead + MLCC resonance.
- **D6. Ground pour on outer signal layers.** Hartley (H10) shows it helping as a coplanar return when it is stitched. Rosenberg (F6) says a floating pour is worse than none, and pouring is optional when a solid inner plane exists. Rule: enforce only "if poured, then GND and stitched" (R6).

### 9.3 Popular rules that are myths or out of scope at our edge rates (do NOT enforce)

- **M1. Split AGND/DGND planes.** Rejected by Hartley (H3, except below 20 kHz audio), Ott (O1), Phil (P6) and Rosenberg (F5). Hubing lists it among the worst EMC practices (Bogatin SIJ 2020). Our board has no precision audio-band analog circuits.
- **M2. Single-point grounding and a separate I/O ground joined at one point.** On Hubing's worst-practices list (via Bogatin SIJ 2020). Not otherwise verified with these experts.
- **M3. "Avoid 90° corners" for signal integrity.** Bogatin RoT #24 says corners matter only when the width in mils exceeds about 5× the rise time in ps. Johnson's EDN 2000 article and Hartley (H13) agree, and Hubing lists the rule as a worst practice. At our edge rates (ns or slower) and 0.1–0.3 mm traces, corners are irrelevant. Acid traps are a DFM topic, not covered here.
- **M4. The 20-H rule.** On Hubing's worst-practices list (via Bogatin SIJ 2020). Archambeault's position on it was not verified.
- **M5. The 3W rule as a hard limit.** Bogatin (B10) and Phil (P10) say crosstalk depends on spacing relative to plane height, coupled length and rise time. No expert source here endorses 3W as a universal rule. Report coupled length together with s/h instead.
- **M6. "Add one 0.1 µF per pin / several values in decades".** Archambeault (A2) and Bogatin (B8, B12 "decap order may be misleading") say loop inductance matters more than value.
- **M7. "A power plane must be at the same voltage as the signals that reference it".** Bogatin (B7): the DC voltage is irrelevant, and only continuity matters.

---

## 11. What could not be verified

- Ott's body text, except the parts read on 2026-12-09 that inspired the schematic rules SCH-001 to SCH-005 (decoupling, common mode on cables, switching supplies, immunity). Chapters 16 and 17 are unread.
- The body text of Archambeault, Johnson (both books) and Sandler's book. Their rules, and Ott's O1-O3 and O5, are at medium or low confidence, based on TOC or reviews only.
- Ott's mixed-signal article: exact title and venue.
- Archambeault's own wording on the 20-H rule, and the split-power-plane study that Hartley cites.
- Sandler's stance on ferrite beads (secondary only), and his "thick copper" interview (no captions).
- These Feranec videos (captions rate-limited): `XumNc480qYo` (decoupling via placement), `ELe1RNa-WC4` (PWR/GND plane position), `4nEd1jTTIUQ`.
- Bogatin's ferrite-bead video `HaLMjVkKYMw`.
- The text of Bogatin's EDN Rules of Thumb #7, #15, #20 and #21 (titles only).
- Course content: FEDEVEL Academy and the Phil's Lab Udemy course.
- Numeric thresholds such as the return-via distance and the stitching pitch for our edge rates. The experts give principles ("closer is better", λ/10–λ/4), not millimetre limits. Any millimetre default in the skill must be labelled as our own engineering choice.
