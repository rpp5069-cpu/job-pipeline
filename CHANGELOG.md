# Changelog

## 2026-12-22

### Greater Philadelphia dashboard — revised video tour

The video tour (`dashboard/media/philly-walkthrough.mp4`, captions and chapters) replaces the December 18 version. Every chapter was re-captured from the deployed page, so the tab bar and charts match what visitors see today, including the cleaned job titles and merged employer names. A new "Entry vs. senior" chapter sits between Top jobs and Skills, and the Skills chapter now shows the Philadelphia-area collection with its note about older postings that have no skills recorded. Narration for unchanged lines reuses the December 18 audio; the ten new or changed lines were made with the same voice (Kokoro v1.0, af_heart, speed 0.9), resampled to 48 kHz and matched in loudness. The tour date is now December 22, 2026, in the video and beside the player. The Entry vs. senior tab gets a "Watch video" button that opens the tour at its chapter, and the page's "Listen: how to use this page" narration now names the Entry vs. senior tab.

The tour can now be rebuilt from `tools/video-tour/philly/` (script, voice settings, capture, build and player checks; see its README). Line 44 (Compare chapter) now reads "A point farther from the center means a higher value on that measure; hover over any point to see the actual figure."

**Published:** commit `b39d849` on `main`, deployed as gh-pages `638ca33` on December 22, 2026. Tour: https://rpp5069-cpu.github.io/job-pipeline/philly.html (Watch the video tour; Entry vs. senior chapter at https://rpp5069-cpu.github.io/job-pipeline/philly.html#tab=levels). MP4: https://rpp5069-cpu.github.io/job-pipeline/dashboard/media/philly-walkthrough.mp4 (7:42). Live checks passed at desktop and phone widths: playback and audio, captions, the Entry vs. senior Watch video jump, and the MP4 download.

## 2026-12-21

### Greater Philadelphia dashboard — entry-level and senior tables

New "Entry vs. senior" tab with two tables, each with its own CSV download: the highest-paid entry-level jobs and the highest-paid senior jobs, ranked by median annual pay. Level comes from words in the job title only (`levelOf()` in `dashboard/philly.html`): entry level, junior, new grad, early career, associate engineer or analyst, level I; and senior, lead, staff, principal, director, vice president, head or chief. Titles with no level word, internships and in-between grades (Senior Associate, Senior Consultant, plain Manager) are in neither table. Degree and experience requirements are not checked: Jooble supplies only a short extract of each posting, and few extracts state them.

## 2026-12-20

### National dashboard — Washington, DC locations

The weekly notebook's `normalize_location()` looked for state names anywhere in the location text, so `Washington, District of Columbia` (USAJobs) and `Washington, DC` (Jooble) became `Washington, WA`, `Fort Washington, PA` became `Fort Washington, WA`, `Charleston, West Virginia` became VA, `Kansas City, Missouri` became KS, and Michigan was never abbreviated. It now reads the state from the part after the city as a whole name (`scripts/locations.py`, with a copy in the notebook; `tests/test_locations.py` checks both).

`scripts/build_cumulative.py` repairs the stored values in `data/all.json` and keeps the originals in `location_raw`: 1,378 `Washington, WA` and 115 `Washington Navy Yard, WA` postings move to DC, 11 `Fort Washington, WA` move to PA (the dashboard had been moving these to Maryland), and 129 `…, Michigan` become MI. Washington State drops from 5,880 to 4,376 postings; DC rises from 110 to 1,603. Older West Virginia and Kansas City postings can't be told apart in the stored text and are left as they are; new collections will be right.

### National dashboard — link preview

Added a description, Open Graph and Twitter card tags to `dashboard/index.html` (published as `dashboard.html`), with a 1200×630 preview image at `dashboard/media/og-dashboard.png`, so LinkedIn and other sites show a preview card for the dashboard link.

## 2026-12-16

### Greater Philadelphia dashboard — data snapshot

**Source:** Philadelphia-area collection (`philly_all.json`), four domains (CS, MBA, DATA_ANALYTICS, AI). Numbers read from a local copy of `philly.html` served at `http://localhost:8033/dashboard/philly.html` using the cleaned archive — not from the live production dashboard.  
**PHL collection filter:** `scripts/collect_philly.py --clean-only` on `philly_all_occupations_2026-12-16.json` — domain filter `four-domain-v1`, keeps only postings whose title matches CS, MBA, DATA_ANALYTICS, or AI keywords.  
**County check:** last part of location must be `PA`; then explicit "County" name in string, else `places[normCity(city)]` from `geo/greater_philly.json` (383 entries covering Philadelphia, Delaware, Montgomery, Chester, Bucks counties).  
**Pay parsing:** `annualPay(salary)` from philly.html — extracts `$…k` pairs, averages them, multiplies for hourly/monthly/weekly/daily; excludes < $25,000 or > $1,000,000. Hourly, daily, weekly or monthly pay that converts to more than $300,000 a year is marked "Pay not verified" in the postings table and left out of rankings, medians and charts.  
**National dedup:** `title.toLowerCase().trim() + '|' + companyKey + '|' + location.toLowerCase() + '|' + posted_date` (matches `normalizePostings()` in philly.html).

| Metric | Value |
|---|---|
| PHL raw archive postings (before clean-only) | 7,499 |
| Kept after domain filter (clean-only) | 518 |
| National postings (all.json) | 83,993 |
| Removed from national because the job title is outside the four domains | 570 |
| Postings in five counties (Philadelphia-area collection) | 437 |
| — Computer science | 174 |
| — Data analytics | 109 |
| — Business (MBA) | 93 |
| — AI | 61 |
| With usable annual pay | 167 |
| Unique job titles (among salaried) | 115 |

#### Top 10 Greater Philadelphia job titles by median annual pay

| Rank | Title | Field | n | Median pay |
|---|---|---|---|---|
| 1 | Senior Director | Data analytics | 1 | $335,000 |
| 2 | AI & GenAI Data Scientist-Director | AI | 1 | $282,500 |
| 3 | AI Portfolio Solution Architect | AI | 1 | $264,900 |
| 4 | Software Engineering Mgr | Computer science | 1 | $238,400 |
| 5 | Executive Director AI-Native Biologics | AI | 1 | $236,000 |
| 6 | Supply Chain & Logistics | Business (MBA) | 1 | $235,400 |
| 7 | Associate Director | CS / MBA / Data analytics | 6 | $225,000 |
| 8 | Quantitative Research Analyst | Data analytics | 2 | $225,000 |
| 9 | Director | Business (MBA) | 1 | $225,000 |
| 10 | Quantitative Researcher | Data analytics | 1 | $225,000 |

### Code changes (inspection-fixes branch)

- **C-1** `scripts/collect_philly.py`: added `clean_only()` — resets `cursor` and `empty_searches` when `KEYWORDS` change, updates `searches_per_sweep` to `len(plan())`; `__main__` block dispatches `--clean-only` flag.
- **C-2** `dashboard/philly.html`: Philadelphia-wide source now checks for at least one domain-labelled posting (`FIELDS.indexOf(p.domain) !== -1`) before switching the page source; prevents showing an empty page when philly_all.json has no domain fields.
- **C-3** `scripts/test_collect_philly.py` (new): 5 unit tests covering `clean_only()` reset on keyword change, cursor-keep when keywords unchanged, missing-file handling, page-1 assertion after reset, and archive structure (skipped when archive absent).
- **C-4** `dashboard/philly.html`: removed "all occupations" from the optional-source comment at line 1466; replaced curly `\u201c - \u201d` with straight `" - "` in job-title notes (lines 249 and 381).
