# Automatic tour refresh

`.github/workflows/tour-refresh.yml` rebuilds both narrated tours (`philly` and `national` kits in this folder) whenever a change to `dashboard/philly.html` or `dashboard/index.html` lands on `main`, and on demand from **Actions → Tour refresh → Run workflow**. Data, media and changelog updates don't start it, and neither does committing a reviewed tour (a push that changes the pages only in the chapter times and "Recorded on" dates the kits write).

It commits nothing and publishes nothing. You review what it built, commit it yourself, and push when you decide to publish.

## What a run does

1. Waits until Deploy Dashboard has published the push, then takes the latest `gh-pages` commit as the snapshot and today's date (Eastern time) as the tour date.
2. For each kit, marks a line for new narration only when its caption or spoken text differs from the installed tour (`baseline_timeline.json`). Lines you haven't edited keep their audio. A new tour date always means a new `intro-02`.
3. Recaptures every chapter, builds the full tour with the kit's own settings (same voice, look, 1280×832 at 30 fps, 0.4 s crossfades), and installs it in the run's copy of the repository.
4. Checks it, and stops the run if anything needs fixing:
   - **Footage:** every beat's highlight must find its part of the page, and the page must load without errors. A failure names the line ID and beat to fix in `script.json`.
   - **Video, captions and narration:** format, frame count and volume match the approved tours; every caption matches `script.json`; every line's audio is the one made for its caption and is a plausible length for it.
   - **Player:** `verify_player.js` passes at desktop and phone widths in Google Chrome.
5. Uploads two artifacts (kept 30 days):
   - **tour-review:** both MP4s, frame grids (one frame every 4 seconds), the check report and logs, and player screenshots. Uploaded even when a check fails, so you can see what went wrong.
   - **tour-files:** `tour.patch` with everything to commit, and `run-info.json`. Uploaded only when every check passed.

The run's summary page lists each check's result.

## After reviewing

From the repository root, on an up-to-date `main`:

```
python tools/video-tour/commit_tour_run.py RUN_ID
```

`RUN_ID` is the number at the end of the run's address. This needs the GitHub CLI (`gh`) signed in. Without it, download **tour-files** from the run page and pass the zip: `python tools/video-tour/commit_tour_run.py tour-files.zip`.

It applies the patch (it refuses if those files have since changed in the same places; then run the workflow again), makes one commit under your own git name and pushes nothing. Pushing it to `main` publishes the tours.

## Changing what the tour says

The workflow can't tell when a caption no longer describes the page. When a section changes, edit its lines in `tools/video-tour/<kit>/script.json` (captions, beats, new lines with new IDs) and commit. Then use **Run workflow**: it narrates only the lines you changed. A weekly read-only review (a scheduled Claude task) compares both live dashboards with their tours and lists the chapters and line IDs that may need new wording.
