# CoDIT 2027 v10 run (plan amendment 2)

- `build_corpus_v10.py` rebuilds `corpus_v10.json.gz` (66,258 postings, sha256 `d163d6216057e8391001c3e27c8d91b86725c98e684cbd4fde390a13ca0ce172`) from the 22 Monday MASTER releases; the corpus file is attached to the `codit-v10-corpus` release.
- `codit2027_v10_run.py` computes every number in Section IV of the v10 paper and the pre-specified tests T1–T5. It refuses to run unless the corpus checksum matches amendment 2.
- `results_v10.json` and `final_run.log`: the final run (N_NULL 1,000; 100 bootstraps; 100 half-splits; seed 2027), executed after amendment 2 was merged (PR #7).
- Method of Reflection stability (paper Section IV-E) was checked separately with the same functions: USAJobs MoR ρ ≤ −0.98 vs Fitness–Complexity ρ ≥ 0.90 when the family threshold moves from 30 to 20/50/75; Jooble both ≥ 0.91.
