# Job Postings Research: AI in the Workforce

A weekly pipeline that collects U.S. job postings in computer science, MBA, data analytics and AI from
USAJOBS and Jooble, maps their skills to O\*NET 24.2, and publishes an interactive dashboard on GitHub Pages.
Built and operated by Rickey Patel as part of Research Assistant work for Dr. Satish M. Srinivasan at Penn State
Great Valley, in collaboration with Dr. Ricky Reyna.

- **National dashboard:** https://rpp5069-cpu.github.io/job-pipeline/dashboard.html
- **Greater Philadelphia page:** https://rpp5069-cpu.github.io/job-pipeline/philly.html
- **About the project:** https://rpp5069-cpu.github.io/job-pipeline/

## How it runs

| Step | Where |
|---|---|
| Weekly collection (Mondays, 06:00 UTC): runs the collector notebook, which writes the weekly MASTER file | `.github/workflows/weekly_job_collection.yml`, `CS_MBA_AI_USAJobs_Jooble_Master_Combiner_v3_Dashboard.ipynb` |
| Each weekly MASTER file is attached to a GitHub release | same workflow |
| Cumulative dataset: every posting seen since June 2026, one record per posting, skills re-mapped | `scripts/build_cumulative.py` → `data/all.json` |
| Greater Philadelphia collection (daily except Mondays, Dec 9–30, 2026) | `.github/workflows/philly_collection.yml`, `scripts/collect_philly.py` |
| Dashboard pages and deploy to GitHub Pages | `dashboard/`, `.github/workflows/deploy-dashboard.yml` |

**Data in this repository's public downloads.** The files published on GitHub Pages omit Jooble snippet text
(`scripts/strip_jooble_text.py` removes it), and the cumulative dataset keeps no descriptions. The weekly
**release files** (`MASTER_*.json`) are the unfiltered collection output: they include Jooble snippets of about 300
characters, and full USAJOBS posting text. Jooble's terms on redistributing snippets have not been confirmed, so please
check them before reusing or re-sharing the Jooble text in those files.

## Architecture and status

- **This repository** holds the weekly collection notebook run by GitHub Actions, the Python scripts, the dashboard and the tests.
- **Data collection and earlier GCP design:** the weekly data files for June–November 2026, which the website's Research page describes as its research snapshot, were collected entirely through this repository's GitHub Actions workflow. All 31 releases published from 2026-06-24 to 2026-11-30 were created by `github-actions[bot]`. An earlier website description of this job-postings pipeline mentioned a GCP design (Cloud Run → Pub/Sub → Dataflow → BigQuery → Vertex AI AutoML). Its code is not in this repository, and this repository does not document where or whether those stages ran. The workflow here collects, releases and publishes through GitHub Actions and GitHub Pages. The workflow also contains two Google-related steps. The `google-github-actions/auth` step (followed by `setup-gcloud`) signs in as a service account through workload identity federation; this repository does not document what that step is needed for. The "Upload master files to Google Drive" step runs `upload_to_drive.py`, which uses Drive-owner OAuth when its three OAuth secrets are set and otherwise falls back to the job's default Google credentials (the service account); which path a given run takes is not visible from the repository. No code in this repository calls Cloud Run, Pub/Sub, Dataflow, BigQuery or Vertex AI. The separate RJLD project ([rjld-gcp](https://github.com/rpp5069-cpu/rjld-gcp)) has its own GCP design, with its code in that repository; it is not part of this pipeline.
- **Status:** the weekly workflow runs in GitHub Actions. Its first run was on 2026-06-24, and it has run 50 times (scheduled and manual). Recent successful runs took about 6 to 9.5 minutes. This describes scheduled activity; this README does not document users, adoption or impact.
- **ROAR variant:** a Penn State ROAR HPC adaptation is [described on the website](https://rickeypatel.com/engineering/roar.html). Its code is not public and is not part of this repository.

## National dashboard map

- The city map sits beside the state map. Each field has its own color and shape, and a marker with a dark outline stands for several nearby places that separate as you zoom in.
- Scrolling over the map scrolls the page. The + / − and reset buttons and city clicks always work; **Enable map interaction** turns on scroll and pinch zoom, dragging and arrow keys until you press Done or Esc, click elsewhere or scroll away.
- Choosing a city filters the page and lists its jobs under Job Listings. **See its job listings** scrolls there, and **Clear city selection** clears only the city.
- Under the two maps are the top cities and a sortable table of the 100 cities with the most postings. Counts under the state map show how many postings are on the map and why the others are not.

## Folders

- `dashboard/`: the national dashboard (`index.html`), the Greater Philadelphia page (`philly.html`), the About page, map data and the video tours.
- `scripts/`: data builders, the domain filter, the location repairs and the technical-skill repair (`skills_v2.py`).
- `analysis/`: the O\*NET mapper (`onet_map_v4.py`) and a frozen analysis plan.
- `tests/`: Python tests and Playwright checks for the dashboard (`npm test`).
- `tools/video-tour/philly/` and `tools/video-tour/national/`: the kits that rebuild the two video tours. Each tour has five narrators, and all five versions must be rebuilt when a tour changes (see each kit's README).
- `CHANGELOG.md`: what changed on the dashboard and when.

## Running locally

Python 3.11. The dashboard pages are static HTML that read `data/all.json`, so any local web server works
once that file is in `data/`. Collection needs USAJOBS and Jooble API keys, which are kept as repository
secrets and never committed.

## Tests

- `python -m pytest tests`: 22 Python tests. On a clean checkout in GitHub Actions (Python 3.11) 17 pass and 5 are skipped: the 5 archive tests in `tests/test_collect_philly.py` need a local file (`C:\Projects\archive\philly_all_occupations_2026-12-16.json`) that is not in this repository. With that file present, all 22 passed on 2026-12-27 on Python 3.13 with `requests` and `pandas` installed. On Windows, set `PYTHONUTF8=1`: one test reads the notebook with the default encoding and fails without it.
- `npm test`: Playwright checks for the dashboard. Not verified in this pass.
- The `Tests` workflow (`.github/workflows/tests.yml`) runs the Python tests with Python 3.11 on pull requests and on pushes to `main` that touch `tests/`, `scripts/` or the notebook. The Playwright checks are not run in CI.

## What runs without keys

The tests need no API keys. Collection needs USAJOBS and Jooble keys. The dashboard reads `data/all.json`; a key-free way to produce that file from the release files has not been verified, and the release files contain the Jooble snippets described above.

## Reuse and data

No license has been chosen for this repository, and public availability does not grant permission to reuse its code, data or documents. Please contact me before reusing anything. The data comes from USAJOBS, Jooble and O\*NET, and each source has its own terms.
