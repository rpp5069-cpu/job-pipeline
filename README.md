# Job Postings Research: AI in the Workforce

A weekly pipeline that collects U.S. job postings in computer science, MBA, data analytics and AI from
USAJOBS and Jooble, maps their skills to O\*NET 24.2, and publishes an interactive dashboard on GitHub Pages.
D.Eng. research, Penn State Great Valley.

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

Jooble posting text is not republished: `scripts/strip_jooble_text.py` removes it from the files on GitHub Pages,
and the cumulative dataset keeps no descriptions.

## Folders

- `dashboard/`: the national dashboard (`index.html`), the Greater Philadelphia page (`philly.html`), the About page, map data and the video tours.
- `scripts/`: data builders, the domain filter, the location repairs and the technical-skill repair (`skills_v2.py`).
- `analysis/`: the O\*NET mapper (`onet_map_v4.py`) and a frozen analysis plan.
- `tests/`: Python tests and Playwright checks for the dashboard (`npm test`).
- `tools/video-tour/philly/`: the kit that rebuilds the Greater Philadelphia video tour (see its README).
- `CHANGELOG.md`: what changed on the dashboard and when.

## Running locally

Python 3.11. The dashboard pages are static HTML that read `data/all.json`, so any local web server works
once that file is in `data/`. Collection needs USAJOBS and Jooble API keys, which are kept as repository
secrets and never committed.
