# Changelog

## 2026-12-26

### National dashboard: new city map, jobs by city, tighter layout

- **City map:** each field has its own color and shape. Nearby places are grouped under one marker with a dark outline and separate as you zoom in. The map now draws across its whole box, so zooming no longer leaves blank strips at the sides.
- **Map controls:** scrolling over the map now scrolls the page. **Enable map interaction** turns on scroll and pinch zoom, dragging and arrow keys; Done, Esc, clicking elsewhere or scrolling away turns it off. **Clear city selection** clears only the city.
- **Jobs by city:** choosing a city now lists its jobs under Job Listings, with a **See its job listings** button.
- **Layout:** shorter header, filters and search; the legend is under the map; the top cities and a new sortable table of cities are under both maps. The counts of postings that are not on the map moved under the state map.
- The video window is centered on both pages.

### National video tour updated for the new map

All five national versions were rebuilt. The map section has new wording and scenes (lines `map-03` to `map-06`) and all footage was recaptured from the updated page. The data, snapshot (gh-pages `dd70e8a`) and tour date (December 25, 2026) are unchanged. The Greater Philadelphia tour did not change.

### Narrator menu on both video tours

Both tour players now have a Narrator menu: **Rickey** (default, custom narration clips), **Heart**, **Michael**, **Emma** and **George** (Kokoro voices). Footage, captions, snapshot and tour date are the same in all five.

| Narrator | National dashboard | Greater Philadelphia |
|---|---|---|
| Rickey | 6:42 | 7:25 |
| Heart | 6:54 | 7:48 |
| Michael | 7:34 | 8:25 |
| Emma | 6:26 | 7:10 |
| George | 7:35 | 8:24 |

- Switching narrator keeps the viewer's place by sentence. Each narrator has its own captions, chapter times and download link, and the Watch video buttons open the chosen narrator at that section.
- The choice is remembered only after the visitor picks a narrator, and applies to both pages.
- The Greater Philadelphia Heart version is the tour published before the custom narration clips (commit `f61e21f`), unchanged. The national one was rebuilt for the new map (above).
- New files: `dashboard/media/<tour>-walkthrough-<narrator>.mp4`, `.en.vtt` and `.chapters.vtt`. Rickey's files keep their names.
- **All five versions must be rebuilt when a tour changes.** See "Narrator menu" in each kit's README.

### Video tours rebuilt with custom narration clips

Both narrated tours now use custom narration clips. Captions, snapshot (gh-pages `dd70e8a`) and tour date (December 25, 2026) are unchanged.

- **Greater Philadelphia** (`dashboard/media/philly-walkthrough.mp4`): **7:26**, 13 chapters (was 7:48).
- **National dashboard** (`dashboard/media/dashboard-walkthrough.mp4`): **6:31**, 12 chapters (was 6:41).

Chapter times in `dashboard/philly.html` and `dashboard/index.html`, the captions, the chapter files and both `baseline_timeline.json` files follow the new audio. Each kit's README explains how to rebuild.

## 2026-12-25 (video tours)

### Video tours — both rebuilt for the Dec 25 site

Both narrated tours were rebuilt from the deployed site at gh-pages `dd70e8a` (tour date and snapshot date December 25, 2026). Published Dec 25 (commit `74c6e60` on `main`, deployed as gh-pages `f5ac6fc`): https://rpp5069-cpu.github.io/job-pipeline/philly.html and https://rpp5069-cpu.github.io/job-pipeline/dashboard.html. On both live pages the player loads the new MP4 (468.27 s and 401.10 s), opens at the chosen chapter and shows the December 25 date.

- **Greater Philadelphia** (`dashboard/media/philly-walkthrough.mp4`): **7:48**, 13 chapters (was 7:41). Every chapter has new footage. Lines `top-04` (reworded for the new 3+ default) and `intro-02` (new date) have new Kokoro narration; the other lines reuse their audio. Chapter times and the "Recorded on" date in `dashboard/philly.html` are updated. From the Entry vs. senior chapter on, the footage shows Titles ranked with set to 1+, as `top-04` tells viewers to do.
- **National dashboard** (`dashboard/media/dashboard-walkthrough.mp4`): **6:41**, 12 chapters (was 6:46). New kit in `tools/video-tour/national` (copied from the Philadelphia kit, with beats for all 50 lines and a README). Every line was generated fresh with Kokoro (af_heart, speed 0.9), and all footage recaptured, so the Era filter no longer appears. Captions are unchanged from `script.json`. `VT_CHAPTERS`, `VT_NAMES` and the "Recorded on" date in `dashboard/index.html` are updated.

`verify_player.js` passes for both pages at desktop and phone widths. The page tests' "video tour" test now passes on a plain checkout: it serves the mock data the other Philadelphia tests use, and `playwright.config.js` starts `http-server`, which answers the Range requests the video needs to seek. If the browser can't play MP4, the playback check is skipped ("needs Google Chrome to play MP4: set CHROME_PATH"); set `CHROME_PATH` to use Google Chrome for the tests.

### Automatic tour refresh

A new workflow, `.github/workflows/tour-refresh.yml`, rebuilds both tours for review. It starts when a change to `dashboard/philly.html` or `dashboard/index.html` lands on `main` (not data, media or changelog updates, and not a push that only commits a reviewed tour), or from Actions > Tour refresh > Run workflow. It takes the latest gh-pages commit as the snapshot and stops if a highlight can't find its part of the page, the page errors, the format, frame count or volume drift, a caption differs from `script.json`, a line's audio doesn't fit its caption, or `verify_player.js` fails at desktop or phone width. It uploads two artifacts for 30 days: `tour-review` (both MP4s, frame grids, check report, logs and player screenshots) and `tour-files` (`tour.patch` and `run-info.json`, only when every check passes). It commits and publishes nothing. After reviewing a run, `python tools/video-tour/commit_tour_run.py RUN_ID` applies the patch as one local commit under your git name. Details in `tools/video-tour/README-refresh.md`.

### Philadelphia tour footage now stays at the default filter

The Entry vs. senior chapter's first beat (line `levels-01`) still set Titles ranked with to 1+, left over from when 1+ was the page's default, so every shot from that chapter on (and the "Figures:" label in the caption band) showed 1+. That beat no longer changes the filter, so the whole tour shows the page's default, 3+ salaried postings; this replaces the 1+ footage described above. Only the video changed: **7:48** (468.27 s), the same length, captions, voice and chapter times as before. The kit's `build.py` also now closes its decoded baseline audio before deleting it, which stopped the build on Windows.

## 2026-12-25 (later)

### Jooble posting text taken off GitHub Pages

- `data/latest.json` on GitHub Pages no longer includes the `description` field for Jooble postings (2,572 records in the Dec 21 file). Jooble's API snippets may not be redistributed. USAJOBS records are unchanged, and the dashboard never read this field, so no chart or table changes.
- The full MASTER CSV, XLSX and JSON copies under `job_outputs/` and `job_pipeline_work/` are no longer published.
- Both deploy workflows now run `scripts/strip_jooble_text.py` and exclude those folders, so later weekly runs stay the same.
- Added a README.

## 2026-12-25

### Site review fixes (Greater Philadelphia page, national dashboard, About page)

**Greater Philadelphia page (`dashboard/philly.html`)**
- The Philadelphia-area collection now goes through the same employer merge and repeat check as the weekly data (`normalizePostings()`). Before, 76 employers appeared under two or more spellings (for example Lockheed Martin and Lockheed Martin Corporation) and 8 postings were counted twice. A remote job that Jooble lists once per town searched is now counted once, keeping the copy listed in one of the five counties.
- Postings whose employer is a placeholder ("Unknown Company", "Confidential", "Indeed" and similar) show as "Employer not named" and are left out of employer counts, the Employers ranking and the radar's employer measure.
- "Titles ranked with" now defaults to 3+ salaried postings, so a single unusual posting can't top the ranking. Old links with `min=1` or `min=2` still work. The entry-level table lists every entry-level title, because there are few.
- A title that is only a rank or a one-word prefix ("Director, Corporate Strategy", "Cyber - AI Engineer") keeps its second part, so different director or Cyber jobs are no longer ranked as one title.
- Skills: the Skills tab opens on technical skills, and the "Key skills" column lists technical skills only (O*NET skills stay in the CSV).
- Pay flows (Sankey): pay bands are fixed in order, highest at the top, with shorter labels and smaller text on phones.

**National dashboard (`dashboard/index.html`)**
- The map note now counts postings with no state listed (remote or nationwide), so its figures add up to the total.
- Monthly Postings by Domain marks the newest month as partial ("Dec 2026 (1–21)") and says so under the chart.
- Relevance Score Distribution is a bar per score, coloured by tier, instead of a smoothed curve.
- The Era filter and the Era column are removed (only 71 of 84,554 postings were historical); old links with `era=` still filter.
- The footer shows the latest run as a date instead of the file name, and the loader no longer shows a downloaded size larger than the total for compressed downloads.

**About page (`dashboard/about.html`)**
- Relevance tiers now match the dashboard and data: Low 2–3, Medium 4–5, High 6–12 (the page said High started at 8). Removed the "two time epochs" wording and added data analytics to the opening line.

**Checked:** the changed pages were run on a copy of the published data (gh-pages `686cc70`, Dec 24) at desktop and phone widths, with no script errors on any tab.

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
