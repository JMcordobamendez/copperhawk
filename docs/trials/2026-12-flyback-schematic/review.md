# Schematic: PASS WITH CHANGES - 72.6/100 (coverage 100 %)

## Reviewed

Stage: Schematic. Parts: 88. Nets: 40.

## Summary

- F1: Input conductor /VIN_P at J1 has only a fuse at the connector: no filter and no transient protection
- F2: Return conductor /VIN_N at J2 reaches ground through the bypass link CM2, which can short out the choke L1

## Findings

### F1 Input conductor /VIN_P at J1 has only a fuse at the connector: no filter and no transient protection

- Severity: major; confidence: medium
- Where: J1, F1, /VIN_P
- Why: The input cable is an antenna for the switching noise of the converter and the path by which fast transients enter. The only part met from the pin of J1 is F1 with value 2A/30V PTC, a fuse that limits current but filters nothing; there is no shunt capacitor and no suppressor on /VIN_P, so nothing at the entry keeps noise off the cable or diverts a surge.
- Recommendation: At J1 add a shunt capacitor from /VIN_P to PGND (or to CHASSIS where there is an enclosure to return to) and a TVS with a short return, and make sure a series impedance such as the other winding of the common-mode choke carries the /VIN_P current. Keep these parts next to the connector.
- How to confirm: With the board running at full load, clamp a current probe around the input cable, both conductors together, and read the common-mode current against frequency; judge it against the product's conducted and radiated limits.
- Source: H. W. Ott, Electromagnetic Compatibility Engineering, Wiley, 2009, ISBN 978-0-470-18930-6, inspired by the book: common-mode current on cables, and filtering and protecting the conductors that leave the board

### F2 Return conductor /VIN_N at J2 reaches ground through the bypass link CM2, which can short out the choke L1

- Severity: major; confidence: medium
- Where: J2, CM2, L1, /VIN_N, PGND
- Why: L1 with value 2.2mH WE-CMB is a common-mode choke on /VIN_N, but the facts show /VIN_N joined to ground through the link CM2, counted as closed. If CM2 is closed in service the return current bypasses L1 and the cable sees the converter's common-mode noise unfiltered. There is also no shunt capacitor and no suppressor on /VIN_N at the connector.
- Recommendation: Leave CM2 and its companion CM1 open in the fitted build so the input current flows through L1, or state why the bypass is closed. Add a shunt capacitor across /VIN_N and /VIN_P at the connectors, before L1, as part of the same input filter as for J1.
- How to confirm: Measure the common-mode current on the input cable with a current probe at full load, once with CM1 and CM2 open and once closed, and compare at the switching harmonics.
- Source: H. W. Ott, Electromagnetic Compatibility Engineering, Wiley, 2009, ISBN 978-0-470-18930-6, inspired by the book: common-mode current on cables, and filtering and protecting the conductors that leave the board

## Questions

- Is the link CM2, and its companion CM1, open or closed in the build that will be fitted, and is L1 meant to carry the input current?
- Does the other winding of L1 sit in series with /VIN_P after F1, and is there an input capacitor or TVS beyond the fuse that the connector facts do not reach?
- Where does the input cable go, how long is it, and is it shielded? Which transient and immunity tests apply?
- R12 and C17, the snubber across D3 and D7, are not fitted: was the rectifier ringing simulated or measured, and will the footprint be populated if the bench shows ringing?
- Which of R5, R6 and R7 does the link RG select in service, and does U1 hold the gate of Q1 low while its own supply is below its undervoltage lockout?
- Do U1 and U2 return to PGND? The facts show their capacitors to PGND but not the ground pin of each IC.
- The bridge capacitors C3, C23 and C24 between PGND and SGND only act when YCAP, YPS and SGCH are closed: are these links closed in service, and what leakage or isolation-test limit bounds the capacitance across the barrier?
- Are C20 and C21 on VOUT ceramic? If the output filter rests on C18 and C19 alone, electrolytics are weak at the higher switching harmonics.

## Done well

- The isolation barrier between PGND and SGND has bridge capacitors C3, C23 and C24, rated for high voltage, selectable by links.
- A snubber footprint, R12 and C17, is already placed across the secondary rectifiers D3 and D7.
- Every recognised IC supply pin has fitted decoupling to its own ground: C8 and C9 on VCC for U1, C4 to C7 on VBUS for U2.
- Q1 has a selectable gate series resistor and a gate pull-down R8.
- The output conductor at J3 has shunt capacitors C18, C19, C20 and C21 to SGND at the connector net.

## Not assessed

- The understanding in understood.md was not confirmed by the designer: no designer was available, so roles, grounds and link states are as the heuristics read them.
- U3 has no supply pin recognised in the facts, so its decoupling was not checked; the designer can say which pin of U3 is its supply and what decouples it.
- The board exists, but the partition and stack-up stage and the routing stage of the consultant review are not built yet, so placement, loops and filter position next to the connectors were not reviewed.
- The coded audit of the board against a fab was not run: it needs the fab and layer count.
- Component values were not judged against datasheets: snubber values, gate resistance, capacitor ratings and the fuse rating are the designer's.

## Score by rule

| Rule | Outcome | Weight |
|---|---|---|
| SCH-001 Isolated grounds of a converter are bridged by a capacitor, or a stated alternative | ok | 4 |
| SCH-002 Each secondary rectifier has an R-C snubber, or a footprint for one | ok | 1.6 |
| SCH-003 Every IC supply pin has a decoupling capacitor on its own net | ok | 4 |
| SCH-004 A power switch gate has series resistance and a defined off state | ok | 1 |
| SCH-005 Every off-board conductor is filtered or protected at the connector, or the reason is stated | finding | 4 |

The mark compares revisions of one design; it is not a certification.
