# Changelog

## 2026-12-16

### Greater Philadelphia dashboard — data snapshot

**Source:** `origin/gh-pages:data/all.json` (83,993 total postings, Jooble + USAJobs).  
**Method:** page defaults — Jooble source only, everything collected, all five counties, all four domains.  
**Dedup key:** `title.toLowerCase().trim() + '|' + companyKey + '|' + location.toLowerCase() + '|' + posted_date` (matches `normalizePostings()` in philly.html).  
**County check:** last part of location must be `PA`; then explicit "County" name in string, else `places[normCity(city)]` from `geo/greater_philly.json` (383 entries).  
**Pay parsing:** `annualPay(salary)` from philly.html — extracts `$…k` pairs, averages them, multiplies for hourly/monthly/weekly/daily; excludes < $25,000 or > $1,000,000.

| Metric | Value |
|---|---|
| National postings (all.json) | 83,993 |
| Removed by dedup | 62 |
| Postings in five counties (Jooble, everything collected) | 584 |
| — CS | 163 |
| — MBA | 168 |
| — Data analytics | 138 |
| — AI | 115 |
| With usable annual pay | 158 |
| Unique title keys (among salaried) | 107 |

#### Top 10 Greater Philadelphia job titles by median annual pay

| Rank | Title | Field | n | Median pay |
|---|---|---|---|---|
| 1 | Automation Engineer | AI | 1 | $335,000 |
| 2 | Systems Architect Prin | CS | 1 | $293,300 |
| 3 | Global Director of Automation Engineering & Technology | AI | 1 | $285,000 |
| 4 | Director | MBA | 1 | $250,000 |
| 5 | SAP Extended Warehouse Management Business Processes Principal Consultant | MBA | 1 | $246,400 |
| 6 | Digital Product Manager | MBA | 1 | $222,900 |
| 7 | Strategic Systems Architect | CS | 1 | $216,400 |
| 8 | Lead Generative AI Data Engineer | AI | 1 | $212,100 |
| 9 | AI/ML Engineering Senior Stf | AI | 1 | $211,900 |
| 10 | Senior DevOps Platform Engineering Manager | CS | 1 | $210,000 |

### Code changes (inspection-fixes branch)

- **C-1** `scripts/collect_philly.py`: added `clean_only()` — resets `cursor` and `empty_searches` when `KEYWORDS` change, updates `searches_per_sweep` to `len(plan())`; `__main__` block dispatches `--clean-only` flag.
- **C-2** `dashboard/philly.html`: Philadelphia-wide source now checks for at least one domain-labelled posting (`FIELDS.indexOf(p.domain) !== -1`) before switching the page source; prevents showing an empty page when philly_all.json has no domain fields.
- **C-3** `scripts/test_collect_philly.py` (new): 5 unit tests covering `clean_only()` reset on keyword change, cursor-keep when keywords unchanged, missing-file handling, page-1 assertion after reset, and archive structure (skipped when archive absent).
- **C-4** `dashboard/philly.html`: removed "all occupations" from the optional-source comment at line 1466; replaced curly `\u201c - \u201d` with straight `" - "` in job-title notes (lines 249 and 381).
