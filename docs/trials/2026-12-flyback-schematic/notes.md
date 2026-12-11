# Notes on the first trial review: flyback fixture, schematic stage

Date: 2026-12-09. SKILL.md as of commit da57b29. SKILL.md and rule SCH-005 were changed after this trial, in
response to it: an outcome that turns on a link position or on the unlisted rest of an off-board path is now
`cannot_tell` or a question, not a finding.

Three fresh reviewers followed SKILL.md literally on `tests/fixtures/flyback/`, with no designer to answer
step 2 and no other knowledge of the board. The files in this folder are run 1 (`understood.md`,
`findings.json`, `review.md`); `review-lint` on run 1 was re-run before copying and is still `clean`.

The judgement below was made by hand against `emc_flyback.kicad_sch` (symbols, DNP flags, text notes) and
`netlist.net`, not against the facts.

**Short version.** The pipeline ran cleanly and gave the same mark three times, but the mark is wrong.
Both findings are artifacts of two known limits of the facts: links count as closed, and `series` stops at
the first part. With SCH-005 judged correctly the review would be all `ok`, and `review-render` then gives
`PASS - 100/100 (coverage 100 %)`. This was checked on a scratch copy; it is not in this folder.

## The board, briefly

The title block calls it an "EMC teaching demo - 24V/12V flyback with EMC knobs". Every header is a knob,
and the schematic text says what each one does:

- `CM1+CM2 fitted = CM choke bypassed   YCAP = Y-caps to chassis   DM = DM choke bypassed`
- `RG: 1-2 = 4.7R, 3-4 = 22R, 5-6 = 100R (fit one)   SNUB = drain RC snubber`
- `CASE (Q1 heatsink = Al case, via MH5): open = floating, 1-2 = PGND, 3-4 = CHASSIS, 5-6 = 1nF to PGND`
- `SGCH = SGND to chassis (earthed output)`; `YPS: 1-2 = 1nF, 3-4 = 10nF pri-sec Y-cap`
- `R12/C17 = DNP output-diode snubber; D3 || D7`
- Section heading: `1. INPUT + SWITCHABLE EMI FILTER (J1/J2 to the two 5 uH LISNs)`

Only R12 and C17 are DNP. The headers are fitted parts, and a bare pin header stays open until someone
places a jumper on it.

Input path from the netlist: J1 → /VIN_P → F1 (PTC) → /VF → D1 (series Schottky, reverse polarity) → /VD →
L1 winding pins 1-2 (CM choke) → /FP. On /FP there is C1 (X capacitor to PGND) and C2 (Y capacitor to /YN,
which YCAP takes to CHASSIS). Then L2 (DM inductor) → VBUS, where C4 to C7 go to PGND. The return runs
J2 → /VIN_N → L1 winding pins 3-4 → PGND, and C3 goes from PGND to /YN. CM1 bypasses L1 pins 1-2, CM2
bypasses L1 pins 3-4, and DM bypasses L2.

## (a) understood.md, statement by statement

| Statement | Verdict |
|---|---|
| 88 parts and 40 nets | Right. |
| "Links (jumpers, option headers) count as closed" | Misleading. The code does not apply it literally: pairs of one header are alternatives, one position at a time, while different headers are all closed together. On this board every header is a knob that stays open without a jumper, so "closed" puts the CM1, CM2 and DM bypasses in circuit, which is the opposite of the board's normal state. |
| Ground nets: CHASSIS (chassis), PGND, SGND (ground) | Right; it matches the schematic note. |
| CHASSIS-PGND bridged by C3 via YCAP; C23, C24 via SGCH, YPS; T1, U4 via SGCH | Right as chains of links, but each one holds only with that knob fitted. T1 and U4 are the converter's isolation crossing, not a CHASSIS path, unless SGCH (earthed output) is fitted. |
| CHASSIS-SGND bridged by SGCH | Right, and it is a knob. |
| PGND-SGND bridged by C3 (via SGCH, YCAP), C23, C24 (via YPS), T1, U4 | Right. |
| Q1: gate /GATE, drain /SW, source /CSRAW; series R5, R6, R7 via RG; pulldown R8 | The wiring is right. Misleading on the resistors: they are alternatives ("fit one"), not three parts at once. The drain clamp (D2, C15, R9, R10, R20) and the drain RC snubber (C16, R11 via SNUB) are not mentioned (no rule needs them). |
| D3, D7: anode /SEC, cathode VOUT; snubber R12 + C17, not fitted | Right; it matches the note. |
| U1: VCC pin with C8, C9 to PGND; none through links | Right. The GND pin of U1 is on PGND, but understood.md does not say so. |
| U2: IN pin on VBUS with C4 to C7 to PGND; C1 to PGND via DM and C2 to SGND via DM, SGCH, YCAP through links | Wrong in part. C1 is the X capacitor of the input filter on /FP, ahead of L2; it reaches VBUS only through the DM bypass. C2 is a Y capacitor from /FP to chassis through YCAP. Neither is decoupling, and "C2 to SGND" holds only if SGCH is fitted as well. |
| U3: no supply pin recognised | Right. The TL431 is a shunt reference with no supply pin. |
| Connector preamble ("first parts met ... does not mean they form a series path") | Right and honest. Nobody downstream acted on it. |
| J1.1 /VIN_P: parts F1; no capacitors; no diodes | Literally true for the net /VIN_P alone, and misleading. The conductor goes on through D1, L1, C1 and C2, then L2 with C4 to C7. It is filtered. |
| J2.1 /VIN_N "joined to a ground or chassis net through CM2"; parts CM2, L1 | Misleading. CM2 is the bypass of L1's second winding. The normal return path goes through L1 to PGND. |
| J3.1 VOUT: D3, D7, R14, R15, R17; C18 to C21 to SGND | Right. C20 and C21 are MLCCs: the BOM text lists CL32A226KAJNNNE. The facts do not say so. |
| J4.1 SGND and J5.1 CHASSIS: capacitors C3, C23, C24 to PGND via links | Right as chains, and conditional on the knobs. The Q1 heatsink path (CASE, C14, MH5; about 30 pF from tab to case per the note) is not mentioned anywhere. |
| Parts with no role: none | Right. |

Two statements are wrong or misleading in ways that drive outcomes: J1, and J2 together with the "closed"
rule. One is wrong but has no effect: U2's links. Everything else is right as far as it goes.

## (b) Lint rounds

| Run | Rounds | What failed |
|---|---|---|
| 1 | 1 (plus a second after a content edit; clean both times) | Nothing |
| 2 | 2 (plus a third after a content edit; clean) | Round 1: `not_assessed: contains the figure 'TL431'; write {nK} and declare it in numbers`. "TL431" was a partial value of U3 (TL431AIDBZR). The fix was to quote the whole value with its ref. The hint pointed at a placeholder that this field does not allow. |
| 3 | 1 | Nothing |

## (c) Findings and outcomes judged by hand

### F1, J1 /VIN_P "has only the fuse F1": wrong

The `series` list stops at F1 because a fuse is the first part met. Followed in the netlist, /VIN_P goes on
through D1, then the first winding of L1 (2.2mH WE-CMB), then C1 1u 50V to PGND and C2 10n 1kV to CHASSIS
(through YCAP), then L2 10uH 3.3A with C4 to C7. The conductor is filtered by a common-mode choke, X and Y
capacitors and a differential LC stage. The finding's own recommendation ("the other winding of the
common-mode choke carries the /VIN_P current", "a shunt capacitor") describes what is already there.

What stays true is that there is no TVS or varistor on the input. For a lab board fed from LISNs, that is
a question or a minor `judgement` note, not a major SCH-005 finding. Run 3 guessed that L1's second winding
sits behind F1. That guess was right, but SKILL.md gave it no way to act on the guess other than a finding.

### F2, "the link CM2 bypasses the choke L1": wrong (an artifact of "links count as closed")

CM2 is a fitted Conn_01x02 with the value "CM bypass -" and is not DNP. It and CM1 are documented knobs:
"CM1+CM2 fitted = CM choke bypassed", under the heading "SWITCHABLE EMI FILTER". Without a jumper the return
current flows through L1. The bypass is the point of the demo, not a defect. The facts turn "can be bypassed
by choice" into "is shorted", and the reviewers had no field to say otherwise.

The extra claim "no shunt capacitor on /VIN_N" is also misleading. C1 and C3 sit on the board side of the
choke, which is the usual place for them. The right output was a question: which knob positions are the
test build?

The recommendations are not useful here either. "Leave CM2 open" restates the default. Run 3's "mark CM2
do-not-populate" would remove the knob the board exists to provide.

### SCH-005 outcome: should be `ok`

- J1 and J2 are filtered as above.
- J3 has C18 to C21; the electrolytics are not alone, because C20 and C21 are MLCCs.
- J4 and J5 are ground conductors, and the runs noted how they reach chassis.

The only fair notes are a question about input transient protection and one about the knob positions.
With this outcome, the mark is 100, not 72.6.

### SCH-001 `ok`: right, but it should carry a note

The rule text accepts a capacitor "directly or through links". C23 and C24 are fitted and reach the barrier
only through YPS, a knob ("1-2 = 1nF, 3-4 = 10nF"). With no jumper on YPS, nothing bridges the barrier.
So the `ok` rests on the same "closed" assumption that produced F2.

It is consistent within the run, and on a board built to switch the Y capacitor it is a fair "the option
is there". It should read "ok, with the bridge selectable by YPS", which the contract has no slot for.

The facts also handle CASE correctly. The pairs of one header are alternatives, so CASE does not tie PGND
to CHASSIS. understood.md never says this.

### SCH-002 `ok`: right as the rule is written

R12 and C17 are DNP, the note says "DNP output-diode snubber", and the rule says a DNP pair is "pass with a
note". Whether a DNP footprint should be a full `ok` in the mark is a question for the rule, not for the
runs.

### SCH-003 `ok`: right

The netlist confirms what the runs had to assume: U1 GND and U2 GND are both on PGND. U1 has C8 and C9 on
VCC, and U2 has C4 to C7 on VBUS.

Run 1's reason also counts "C1 through DM" as U2 decoupling. That is wrong (C1 is the input X capacitor
ahead of L2) but harmless. Runs 2 and 3 correctly excluded C2.

### SCH-004 `ok`: right

RG selects one of R5, R6 or R7 between /DRV and /GATE, and R8 10k goes from /GATE to /CSRAW, the source.

## (d) What the contract failed to prevent, or forced

| Item | Effect in the runs | Kind of fix |
|---|---|---|
| Links count as closed, with no way to declare one open or unknown; the brief has only `[roles]` and `[grounds]` | Forced F2. SCH-001 `ok` rests on it. All three runs guessed at the production state. | Missing brief and fact field (link state per header position), plus SKILL.md wording: an outcome that rests on an undeclared link is a question or `cannot_tell` |
| The schematic's own text notes are not in the facts | The designer's answer to the question all three runs asked ("CM1+CM2 fitted = CM choke bypassed", "fit one", "DNP output-diode snubber") was on the sheet, but "only the facts are facts" kept it out | Missing fact kind (schematic text, shown in understood.md) |
| `sch.offboard` `series` stops at the first part | Forced F1. The runs could not follow /VIN_P past F1. | Missing fact field (the full chain from the pin to the first shunt capacitor, with the shunts along it); SKILL.md wording: a chain that ends at a fuse, diode or link is not the whole path |
| Confidence scale: `medium` means "outside the schematic" | Both artifacts went out as major and medium, although the deciding parts were inside the schematic and only outside the facts | SKILL.md wording (missing in the facts but inside the schematic → `low` or `cannot_tell`) |
| Step 2 skipped with no designer | The safety net meant to catch the J1, J2 and link-state errors was absent, and nothing downgraded what followed | SKILL.md wording (unconfirmed understanding caps confidence on outcomes that rest on roles or link state) |
| SCH-003 has no IC ground net | All runs assumed PGND from where the capacitors go. That was right here, by luck. | Missing fact field (`ground_net` of the IC's ground pin) |
| No "ok with a note" | Notes ended up spread over `reason`, `done_well` and `questions`, differently in each run (SCH-001, SCH-002) | Contract field (an optional `note` on an outcome) and SKILL.md wording |
| SCH-005 is judged per conductor, but the outcome is per rule | Mixed pass and fail conductors and the "note how ground conductors reach chassis" have no home | SKILL.md wording, or one outcome per fact |
| understood.md prints "pin 7 (VCC)", which the digit rule rejects in prose | Runs rephrased as "the VCC pin of U1"; understood.md models a style the lint fails | Facts output wording (print pin names, not numbers) |
| Lint hint `write {nK} and declare it in numbers` in a field where placeholders are not allowed | Misled run 2 for one round | Linter issue (the hint should depend on the field: "quote the whole value with its ref, or rephrase") |
| Count words ("two capacitors"): allowed or "figures spelt out"? | Every run avoided them by listing refs | SKILL.md wording |
| Where to say that stages 2 and 3 are not built, and whether to run the audit when a board exists | All put it in `not_assessed`; none ran the audit | SKILL.md wording (minor) |
| Weights in the score table are unexplained | Not needed to act | SKILL.md wording (minor) |
| Outcome reasons are not checked against the facts' meaning | Run 1 counted C1 as decoupling | Not a lint job; it goes away with the link-state fix |

## (e) Marks and changes between runs

| Run | Mark | Outcomes | Findings |
|---|---|---|---|
| 1 | PASS WITH CHANGES - 72.6/100 (coverage 100 %) | SCH-001 to SCH-004 ok, SCH-005 finding | F1 = J1 fuse only, F2 = CM2 bypasses L1 |
| 2 | same | same | same two, same order |
| 3 | same | same | same two, order swapped (F1 = CM2, F2 = J1) |

The substance is identical. Only the wording differs:

- Run 2 hedges F1 ("if a filter already sits behind F1, state it"). Runs 1 and 3 put PGND in the `where`
  of the CM2 finding; run 2 does not.
- Run 3 says in F2 that L1's second winding and CM1 may sit behind F1, and recommends marking CM2 DNP.
- Run 1's SCH-003 reason counts C1 through DM; runs 2 and 3 exclude C2 instead.
- Questions: 8, 7 and 8. `done_well`: 5, 4 and 4.

The agreement shows that the facts and the contract drive the result, not the reviewer. It also shows that
three runs can agree and all be wrong, so repeatability does not stand in for checking against the sheet.

## (f) Changes to consider before C1, in order of value

1. **Link state.** Add a `[links]` table to the brief: open, closed or position, per header. Facts treat an
   undeclared option header as unknown, not closed, and an outcome that turns on an unknown link becomes
   `cannot_tell` with a question. This removes F2 and makes SCH-001 honest.
2. **The whole off-board path.** `sch.offboard` follows the conductor through fuses, series diodes, choke
   windings, inductors and bypass links up to the first shunt capacitor to ground, and lists the shunts on
   the way. On this board J1 would show F1, D1, L1, C1, C2 and L2. This removes F1.
3. **Schematic text as facts.** Carry the sheet's text notes into `facts.json` and `understood.md`, so the
   designer's own words ("fit one", "CM1+CM2 fitted = CM choke bypassed", "DNP output-diode snubber") reach
   the reviewer even when the designer is not there to answer.
4. **Confidence and the missing designer in SKILL.md.** A deciding part that is in the schematic but not in
   the facts means `low` or `cannot_tell`, not `medium`. With understood.md unconfirmed, findings that rest
   on link state or on a truncated fact are questions.
5. **Small contract and lint fixes.** Add an optional `note` on an outcome (ok with a note) and the IC
   ground net in `sch.supply_pin`. Also: a field-aware lint hint, pin names instead of numbers in
   understood.md, and a sentence on count words.
