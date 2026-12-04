# CoDIT 2027 v10b run (plan amendment 3, corrigendum)

Same postings, design, tests and pass marks as v10. The only change: the pipeline's substring-matched
technical skills, which are appended to the text before O*NET mapping, are repaired with
`skills_v2.py` first (e.g. "Scala" was matched inside "scalable" and added Programming).

- `build_corpus_v10b.py` → `corpus_v10b.json.gz` (sha256 `2f7dcb97…305e`)
- `codit2027_v10b_run.py` → `results_v10b.json`, `run_v10b.log` (N_NULL 1,000; 100 bootstraps; 100 half-splits; seed 2027)
- Paper v10.2 numbers come from this run. v10 results are superseded.
