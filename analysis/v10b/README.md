# CoDIT 2027 analysis, v10b run (plan amendment 3)

Code, results and occupation-by-skill matrices for the CoDIT 2027 skill co-occurrence network analysis.
The pre-specified tests, pass marks and parameters are in `../codit2027_analysis_plan.json`; this run implements
amendment 3, which repairs the substring-matched technical skills before O*NET mapping (for example, "Scala" had been
matched inside "scalable" and added Programming).

## Files

| File | What it is |
|---|---|
| `build_corpus_v10b.py` | Builds the corpus from the 22 weekly releases (July 6 to November 30, 2026): one record per posting, USAJOBS text cut to 600 characters, Jooble records from the November 16, 23 and 30 releases excluded |
| `codit2027_v10b_run.py` | Runs the full analysis: PPMI networks, curveball null (N = 1,000, seed 2027), directed backbone, Fitness–Complexity SCI, hybrid index, tests T1–T5 |
| `core_v10_parts.py` | Shared functions: null model, backbone, complexity, occupation families, salary model |
| `onet_map_v4.py` | Word-boundary O*NET 24.2 mapper (35 skills); identical to `../onet_map_v4.py` |
| `skills_v2.py` | Technical-skill repair used by amendment 3 |
| `occupation_families.json` | The 28 ordered title rules that assign occupation families (also in `core_v10_parts.FAMILIES`) |
| `occ_skill_counts_usajobs.csv` | Occupation-by-skill counts, USAJOBS: 22 families × 35 skills |
| `occ_skill_counts_jooble.csv` | Occupation-by-skill counts, Jooble: 27 families × 35 skills |
| `results_v10b.json` | Output of the run |

The count matrices are the X<sub>oj</sub> inputs to the RCA step: for each family with at least 30 O*NET-mapped postings
in that source, the number of mapped postings listing each skill. `n_postings` is the number of mapped postings in the family.

## Corpus

`corpus_v10b.json.gz` (11.2 MB) is not published. It contains the text of commercial Jooble postings, which may not be
redistributed under Jooble's API terms. Its SHA-256 is recorded in plan amendment 3 and is checked by the run:

```
2f7dcb97dfa28639d38614fbb9129d1919066f42b467a1ac41f5aa9e9210305e  corpus_v10b.json.gz
```

The corpus is available from the corresponding author on request.

## Running

```
python build_corpus_v10b.py                      # needs the weekly MASTER_*.json releases
python codit2027_v10b_run.py corpus_v10b.json.gz ../codit2027_analysis_plan.json results_v10b.json
```

Python 3 with numpy, pandas, scipy, networkx, statsmodels, numba and python-louvain.
