# Greater Philadelphia video tour kit

This folder rebuilds the narrated video tour of the Greater Philadelphia page (`dashboard/philly.html`). Its output is `dashboard/media/philly-walkthrough.mp4` with its captions and chapters. Everything needed to change or rebuild the tour is here. Don't guess at the voice or rebuild the workflow from scratch.

**Style reference:** the approved tour of December 22, 2026, in `dashboard/media/philly-walkthrough.mp4` (7:41, 13 chapters). It has the same look as the December 18 original: page footage with a yellow spotlight, a dark caption band with word-by-word highlighting, and a title card and an end card. New work should match it.

## What's here

| File | What it is |
|---|---|
| `script.json` | **Source of the narration and captions.** Chapters, then one entry per line: `id`, `chapter`, `caption` (what viewers read), optional `spoken` (what the voice says, only if it differs), `audio` (`baseline` = reuse the line from the current MP4, `kokoro` = generate it), and `beats` (from which word the footage changes, and what it shows). `{tour_date}` is filled from `config.json`. |
| `config.json` | Settings: `tour_date`, `snapshot` (date and gh-pages commit for the footage), voice, audio mix, spoken substitutions, video and timing. |
| `pronunciation.md` | Spoken-text swaps and words already checked. |
| `baseline_timeline.json` | Times of every line in the current MP4 (start, end, word offsets). `baseline` lines are cut from the MP4 at these times. Captions and chapter times are generated from the timeline. |
| `narration.py` | Generates line audio with the tour voice into `work/narration/`. |
| `capture.js` | Captures the footage (one still per beat) from the dashboard snapshot into `work/stills/`. |
| `build.py` | Builds the MP4, the captions (`.en.vtt`), the chapters (`.chapters.vtt`) and the chapter times for the page. `--install` puts them in place. |
| `verify_player.js` | Checks the Watch video buttons, the player, the MP4 download, audio and captions at desktop and phone widths. |
| `setup.py` | One-time setup: voice model files, caption font, dashboard snapshot. |
| `package.json`, `package-lock.json`, `requirements.txt` | Pinned Node and Python dependencies. |

`work/` and `node_modules/` are created by the kit and ignored by git: model files, stills, narration clips and build outputs never go in the repository. The kit needs no passwords, keys or tokens.

## Settings used for the approved tour

- **Voice:** Kokoro v1.0 through `kokoro-onnx` 0.6.1, model files `kokoro-v1.0.onnx` and `voices-v1.0.bin` (from the kokoro-onnx `model-files-v1.0` release; `setup.py` checks their SHA-256), voice **`af_heart`**, speed **`0.9`**, language **`en-us`**. The voice is deterministic: the same text gives the same audio, and it reproduces the December 18 lines exactly.
- **Audio:** Kokoro writes 24 kHz mono. It's **resampled** to 48 kHz with ffmpeg's soxr resampler, never relabelled (relabelling speeds the voice up: the "chipmunk" problem). Mix gain **0.92**, mono, AAC 128 kb/s in the MP4. The finished tour averages about **−23.6 dB** mean volume (ffmpeg `volumedetect`). Reused (`baseline`) lines are cut from the current MP4 with 0.08 s before and 0.12 s after each line, and 12 ms fades at the cuts.
- **Spoken text:** captions keep the page's wording; the voice gets `O*NET` → "O-net", `$150,000` → "150,000 dollars", ` vs. ` → " versus " (see `pronunciation.md`).
- **Two separate dates:** `tour_date` is when the tour was finalized (title card, line `intro-02`, the note beside the player). `snapshot.date` is when the dashboard figures were captured, and it's printed on every page shot. Changing one doesn't change the other. `snapshot.gh_pages_commit` pins the exact site and data the footage shows.
- **Video:** 1280×832 at 30 fps (page 1280×720 and a 112 px caption band), H.264 (libx264, veryfast, CRF 20), 0.4 s crossfades.
- **Timing:** a line starts 0.5 s into its chapter. Gaps are kept from the baseline where two lines sat next to each other there; otherwise 1.3 s after a chapter's first line and 0.4 s between other lines. A chapter ends 0.8 s after its last line. A new line's length comes from its audio.

## Setup from a fresh checkout

You need Python 3.10+, Node 18+ (Node 22 was used), ffmpeg (6.1 was used) and git on your PATH, plus Google Chrome for checking playback (Playwright's own Chromium can't play MP4). From the repository root:

```
cd tools/video-tour/philly
npm ci
pip install -r requirements.txt
python setup.py
```

Point the scripts at Chrome with `CHROME_PATH`. PowerShell: `$env:CHROME_PATH = "C:\Program Files\Google\Chrome\Application\chrome.exe"`. Linux and macOS: `export CHROME_PATH=/usr/bin/google-chrome`. For capture only, `npx playwright install chromium` also works without `CHROME_PATH`.

## Common jobs

All commands run from `tools/video-tour/philly`.

### Check a chapter without changing anything

```
node capture.js levels
python build.py segment levels
```

`work/out/segment-levels.mp4` holds that chapter alone, at the same times as in the full tour. Its first 0.4 s differs from the full tour, because there the chapter fades in from the previous one.

### Replace a single chapter

1. Edit that chapter's lines in `script.json`: captions, beats, or new lines (give new lines a new `id`). Set `"audio": "kokoro"` on every line whose wording changed or that is new.
2. If the dashboard has changed since the snapshot, update `snapshot.gh_pages_commit` and `snapshot.date` in `config.json` (the commit is the latest on the `gh-pages` branch: `git ls-remote origin gh-pages`), then run `python setup.py` again.
3. Generate the narration and capture the footage:
   ```
   python narration.py
   node capture.js <chapter>
   ```
4. Look at the chapter: `python build.py segment <chapter>`.
5. Build the tour with that chapter replaced and everything else kept from the current MP4: `python build.py chapter <chapter>`. If the tour date also changes, list `intro` too, because the title card and line `intro-02` show it.
6. Check `work/out/philly-walkthrough.mp4`, then install it: `python build.py chapter <chapter> --install`. This copies the MP4 and both caption files to `dashboard/media`, writes the chapter times, chapter names and tour date into `dashboard/philly.html`, and makes the new tour the baseline (`baseline_timeline.json`).
7. Set the changed lines back to `"audio": "baseline"` in `script.json` (they're in the new MP4 now) and commit.

### Change the tour date

Set `tour_date` in `config.json`. Set `"audio": "kokoro"` on `intro-02`, run `python narration.py intro-02`, then `python build.py chapter intro --install`. `snapshot.date` stays as it was unless the footage is captured again.

### Rebuild the whole tour

```
node capture.js
python build.py full                       # baseline lines reused, kokoro lines from work/narration
python narration.py --all && python build.py full --audio kokoro-all    # every line freshly generated
```

### Captions and chapter times

You never edit the `.vtt` files or the page's chapter times by hand. `build.py` writes the captions from `script.json` and the timeline, the chapter file from the chapter starts, and (with `--install`) `TOUR_CHAPTERS`, `TOUR_NAMES` and the "Recorded on" date in `dashboard/philly.html`. A tab gets a Watch video button when it has a chapter.

### Check the player

```
node verify_player.js                      # the working copy, laid over the snapshot site
node verify_player.js --url https://rpp5069-cpu.github.io/job-pipeline/philly.html   # after publishing
```

It checks, at desktop and phone widths, that every tab has a Watch video button, that the Entry vs. senior button opens the tour at its chapter, that the player and the MP4 download link use `philly-walkthrough.mp4` with the expected length, that audio plays, that the caption on screen is the script's line, and that the date beside the player is `tour_date`. Then run the page tests in `tests/dashboard.spec.js` (`-g "video tour"`).

## Publishing

Publishing is a separate, approved step: push the commit to `main`, let the Deploy Dashboard workflow finish, run `node verify_player.js --url …` against the live page, then record the published commit and the tour URL in `CHANGELOG.md`.

## Troubleshooting

- **The voice sounds sped up or too high:** audio was relabelled instead of resampled. Use `narration.py`, which resamples with soxr.
- **"the caption differs from the baseline tour":** a `baseline` line's wording changed, so its old audio no longer fits. Set it to `kokoro` and run `narration.py` for it.
- **"missing still":** run `node capture.js <chapter>` (the stills live in `work/`, not in git).
- **A word sounds wrong:** check its phonemes (see `pronunciation.md`), then add a swap or a `spoken` field.
