# Changelog

## 2026-12-16

### Greater Philadelphia dashboard — data snapshot

**Measured from `origin/gh-pages:data/all.json`, Jooble source, five-county filter (Philadelphia, Delaware, Montgomery, Chester, Bucks).**

| Metric | Value |
|---|---|
| National postings (Jooble + USAJobs) | 83,993 |
| Removed by dedup | 48 |
| Postings in five counties (CS / MBA / AI / DA domains) | 584 |
| — CS | 163 |
| — MBA | 168 |
| — Data analytics | 138 |
| — AI | 115 |
| With usable annual pay | 158 |
| Unique normalized job titles | 107 |

#### Top 10 Greater Philadelphia job titles by median annual pay

| Rank | Title | Field | n | Median pay |
|---|---|---|---|---|
| 1 | Automation Engineer | AI | 1 | $335,000 |
| 2 | Systems Architect Prin | CS | 1 | $293,300 |
| 3 | Global Director of Automation Engineering & | AI | 1 | $285,000 |
| 4 | Director | MBA | 1 | $250,000 |
| 5 | SAP Extended Warehouse Management Business Partner | MBA | 1 | $246,400 |
| 6 | Digital Product Manager | MBA | 1 | $222,900 |
| 7 | Strategic Systems Architect | CS | 1 | $216,400 |
| 8 | Lead Generative AI Data Engineer | AI | 1 | $212,100 |
| 9 | AI/ML Engineering Senior Stf | AI | 1 | $211,900 |
| 10 | Senior DevOps Platform Engineering Manager | CS | 1 | $210,000 |

### Code changes (inspection-fixes branch)

- **C-1** `scripts/collect_philly.py`: added `clean_only()` — resets cursor and `empty_searches` when KEYWORDS change, updates `searches_per_sweep` to `len(plan())`; updated `__main__` block to dispatch `--clean-only` flag.
- **C-2** `dashboard/philly.html`: Philadelphia-wide source now checks for at least one domain-labelled posting before switching the page source.
- **C-3** `scripts/test_collect_philly.py` (new): 5 unit tests covering `clean_only()` reset, cursor-keep when keywords unchanged, missing-file handling, page-1 assertion after reset, and archive structure.
- **C-4** `dashboard/philly.html`: removed "all occupations" from the optional-source comment; replaced curly `" - "` with straight quotes on lines 249 and 381.
