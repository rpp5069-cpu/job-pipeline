# National dashboard video tour kit

This folder rebuilds the narrated video tour of the national dashboard (`dashboard/index.html`, published as `dashboard.html`). Its output is `dashboard/media/dashboard-walkthrough.mp4` with its captions and chapters. It works the same way as the Greater Philadelphia kit in `tools/video-tour/philly`, and uses the same voice, look and build steps. Don't guess at the voice or rebuild the workflow from scratch.

**Style reference:** the tour of December 26, 2026, in `dashboard/media/dashboard-walkthrough.mp4` (6:31, 12 chapters). It has the same look as the Philadelphia tour: page footage with a yellow spotlight, a dark caption band with word-by-word highlighting, and a title card and an end card. It is narrated with custom narration clips.

## What's here

| File | What it is |
|---|---|
| `script.json` | **Source of the narration and captions.** Chapters, then one entry per line: `id`, `chapter`, `caption` (what viewers read), optional `spoken` (what the voice says, only if it differs), `audio` (`baseline` = reuse the line from the current MP4, `kokoro` = generate it), and `beats` (from which word the footage changes, and what it shows). `{tour_date}` is filled from `config.json`. |
| `config.json` | Settings: `tour_date`, `snapshot` (date and gh-pages commit for the footage), `page` (the page file and its source in the repository), voice, audio mix, spoken substitutions, video and timing. |
| `pronunciation.md` | Spoken-text swaps and words already checked. |
| `baseline_timeline.json` | Times of every line in the current MP4 (start, end, word offsets). `baseline` lines are cut from the MP4 at these times. Captions and chapter times are generated from the timeline. |
| `narration.py` | Generates Kokoro audio into `work/narration/`. Not used for the current tour: it would overwrite the custom clips. |
| `capture.js` | Captures the footage (one still per beat) from the dashboard snapshot into `work/stills/`. Its header lists the beat actions. |
| `build.py` | Builds the MP4, the captions (`.en.vtt`), the chapters (`.chapters.vtt`) and the chapter times for the page. `--install` puts them in place. |
| `verify_player.js` | Checks the Watch video buttons, the player, the MP4 download, audio and captions at desktop and phone widths. |
| `setup.py` | One-time setup: voice model files, caption font, dashboard snapshot. |
| `package.json`, `package-lock.json`, `requirements.txt` | Pinned Node and Python dependencies. |

`work/` and `node_modules/` are created by the kit and ignored by git: model files, stills, narration clips and build outputs never go in the repository. The kit needs no passwords, keys or tokens.

## Settings

- **Narration:** custom narration clips, one per line, in `work/narration/<line id>.wav`. They are made outside this repository, and neither the clips nor anything used to make them belongs in it.
- **Audio:** the clips are 48 kHz mono 16-bit WAV. Mix gain **0.92**, AAC 128 kb/s in the MP4. The December 26 tour averages about **−22.7 dB** mean volume (ffmpeg `volumedetect`).
- **Spoken text:** captions keep the page's wording; see `pronunciation.md` for readings that differ.
- **The `kokoro` names:** `"audio": "kokoro"` in `script.json` and `--audio kokoro-all` mean "use the clip in `work/narration`". The `voice` block in `config.json` is only read by `narration.py`.
- **Two separate dates:** `tour_date` (title card, line `intro-02`, the "Recorded on" note beside the player) and `snapshot.date` (printed on every page shot). `snapshot.gh_pages_commit` pins the exact site and data the footage shows.
- **Video:** 1280×832 at 30 fps (page 1280×720 and a 112 px caption band), H.264 (libx264, veryfast, CRF 20), 0.4 s crossfades.
- **Timing:** a line starts 0.5 s into its chapter, 1.3 s after a chapter's first line and 0.4 s between other lines (gaps are kept from the baseline where two lines sat next to each other there), and a chapter ends 0.8 s after its last line.

## What the footage shows

The tour walks down the page with the filters at their defaults, except where a caption says otherwise: `filters-06` sets the domain to AI (Reset all clears it at the start of the job search chapter), the job search types "Pyth", picks Python and presses Show jobs, `map-04` zooms the city map in once and `map-05` resets it, `map-07` selects Pennsylvania and `map-08` presses Clear, and the Top skills chapter opens the Python spotlight. Highlights stay below the sticky filter bar unless they are part of it.

## Setup from a fresh checkout

You need Python 3.10+, Node 18+ (Node 22 was used), ffmpeg (6.1 was used) and git on your PATH, plus Google Chrome for checking playback (Playwright's own Chromium can't play MP4). From the repository root:

```
cd tools/video-tour/national
npm ci
pip install -r requirements.txt
python setup.py
```

Point the scripts at Chrome with `CHROME_PATH`. PowerShell: `$env:CHROME_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"`. Linux and macOS: `export CHROME_PATH=/usr/bin/google-chrome`.

## Narration clips

Before building, put one clip per line in `work/narration/`, named `<line id>.wav` (48 kHz mono 16-bit), saying that line of `script.json`. Git ignores the folder.

**Don't run `narration.py` for this tour.** It writes Kokoro audio into the same folder and would overwrite the custom clips.

## Common jobs

All commands run from `tools/video-tour/national`.

### Check a chapter without changing anything

```
node capture.js map
python build.py segment map
```

`work/out/segment-map.mp4` holds that chapter alone, at the same times as in the full tour.

### Replace a single chapter

1. Edit that chapter's lines in `script.json`. Set `"audio": "kokoro"` on every line whose wording changed or that is new.
2. If the dashboard has changed since the snapshot, update `snapshot.gh_pages_commit` and `snapshot.date` in `config.json` (`git ls-remote origin gh-pages`), then run `python setup.py` again.
3. Add the changed lines' clips to `work/narration/`, then `node capture.js <chapter>`.
4. Look at it: `python build.py segment <chapter>`.
5. `python build.py chapter <chapter>`, check `work/out/dashboard-walkthrough.mp4`, then `python build.py chapter <chapter> --install`. This copies the MP4 and both caption files to `dashboard/media`, writes `VT_CHAPTERS`, `VT_NAMES` and the "Recorded on" note into `dashboard/index.html`, and makes the new tour the baseline.
6. Set the changed lines back to `"audio": "baseline"` and commit.

### Change the tour date

Set `tour_date` in `config.json`, set `"audio": "kokoro"` on `intro-02`, replace its clip, then `python build.py chapter intro --install`.

### Rebuild the whole tour

```
node capture.js
python build.py full --audio kokoro-all --install     # with every clip in work/narration
```

### Check the player

```
node verify_player.js
node verify_player.js --url https://rpp5069-cpu.github.io/job-pipeline/dashboard.html   # after publishing
```

It checks, at desktop and phone widths, that each section has its Watch video button, that the Map button opens the tour at its chapter, that the player and the MP4 download use `dashboard-walkthrough.mp4` with the expected length, that audio plays, that the caption on screen is the script's line, and that the date beside the player is `tour_date`. Then run the page tests in `tests/dashboard.spec.js` (`-g "video tour"`).

## Publishing

Publishing is a separate, approved step: push the commit to `main`, let the Deploy Dashboard workflow finish, run `node verify_player.js --url …` against the live page, then record the published commit and the tour URL in `CHANGELOG.md`.

## Troubleshooting

- **"WARN nothing to highlight" from capture.js:** the selector in that beat's `hl:` no longer matches the page. Fix the beat in `script.json`.
- **The voice sounds sped up or too high:** audio was relabelled instead of resampled. Resample the clip to 48 kHz.
- **"the caption differs from the baseline tour":** Set it to `kokoro` and replace its clip.
- **"missing still":** run `node capture.js <chapter>`.
