# Testing and validation

Run the [test and replay commands](reproducibility.md) from the project root. The public tests cover exact cohort counts, tracking denominators, weighted contributions, linked distributions, cluster frequencies, projection geometry, figure exports and approved artifact hashes. The presentation checks compare 26 slides and pages, the embedded scientific figures and the 21 link occurrences.

The suite reports explicit skips when the pinned CSVs, SQLite database or per-app assignments are absent. Run it with `APPPRIVACY_REPLAY_ROOT` pointing to the freshly generated replay to exercise those checks. It compares the replay audit with the files from that run and the published scientific manifest with the released aggregates.

Figure reproduction uses fixed aggregate inputs and a documented environment. A numerical warning from a particular BLAS backend must be evaluated against the coordinate and scientific checks. See [reproducibility](reproducibility.md).
