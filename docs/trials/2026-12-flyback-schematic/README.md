# Trial review: flyback fixture, schematic stage (2026-12-09)

`review.md` is the raw output of the first trial review (run 1), kept as it was written. Both of its findings
were judged wrong by hand against the schematic: one is an artifact of treating links as closed, the other of
reading `sch.offboard.series` as the whole path. `notes.md` explains both and lists the changes they led to.

The other files are the inputs and outputs of that run: `understood.md` and `findings.json`. `findings.json` is a
historical record. It passed `review-lint` under the contract of that day; it no longer does, because the contract
now also requires the top-level keys `understanding_confirmed` and `assumptions`.
