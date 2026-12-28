"""Builds the Greater Philadelphia video tour.

    python build.py full [--audio kokoro-all] [--install]
        Render every chapter from work/stills. Line audio comes from the baseline MP4 ("baseline" lines) or from
        work/narration ("kokoro" lines; --audio kokoro-all uses narration for every line).
    python build.py chapter <id> [<id> ...] [--install]
        Replace these chapters and keep every other chapter's picture and sound from the baseline MP4.
    python build.py segment <id>
        Render one chapter alone (same times as in the full tour) to work/out/segment-<id>.mp4, for checking.

--install copies the MP4 and captions to dashboard/media, writes the chapter times into dashboard/philly.html and
makes the new tour the baseline (baseline_timeline.json). Outputs go to work/out first.
"""
import json, os, re, shutil, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from common import KIT, ROOT, WORK, load_config, load_script, spoken_text, load_baseline

cfg = load_config(); script = load_script(cfg); base, base_doc = load_baseline(cfg)
V, M, TM = cfg['video'], cfg['mix'], cfg['timing']
FPS, W, H, PH, SR = V['fps'], V['width'], V['height'], V['page_height'], M['sample_rate']
OUT = os.path.join(WORK, 'out'); STILLS = os.path.join(WORK, 'stills'); NARR = os.path.join(WORK, 'narration')
os.makedirs(OUT, exist_ok=True)
CH = [(c['id'], c['name']) for c in script['chapters']]; CHN = dict(CH); ORDER = [k for k, _ in CH]
LINES = script['lines']
BASE_MP4 = os.path.join(ROOT, cfg['baseline']['mp4'])

def run(*a): subprocess.run(list(a), check=True)

# ── baseline audio (decoded once)
_base_audio = None
def base_audio():
    global _base_audio
    if _base_audio is None:
        tmp = os.path.join(OUT, 'baseline.wav'); run('ffmpeg', '-v', 'error', '-y', '-i', BASE_MP4, '-vn', '-ac', '1', '-ar', str(SR), tmp)
        with wave.open(tmp) as w: _base_audio = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)
        os.remove(tmp)  # after the file is closed: Windows can't delete an open file
    return _base_audio

def read_wav(f):
    w = wave.open(f); assert w.getframerate() == SR, f'{f} is not {SR} Hz'
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32)

def pause_anchored(words, x, dur):
    """Word start offsets for new audio: sentence and comma pauses found in the audio anchor the words around them."""
    fr = SR // 100; m = len(x) // fr; r = np.sqrt((x[:m * fr].reshape(m, fr) ** 2).mean(1)); sil = r < r.max() * 0.03
    pauses, k = [], 0
    while k < m:
        if sil[k]:
            j = k
            while j < m and sil[j]: j += 1
            if j - k >= 12 and k > 5 and j < m - 5: pauses.append((k / 100, j / 100))
            k = j
        else: k += 1
    cuts = [j for j, w in enumerate(words[:-1]) if w[-1] in ',;:.' and w != 'vs.']
    if len(pauses) > len(cuts) and cuts:
        keep = sorted(sorted(range(len(pauses)), key=lambda q: pauses[q][1] - pauses[q][0])[-len(cuts):]); pauses = [pauses[q] for q in keep]
    if cuts and len(cuts) == len(pauses):
        groups, a0, w0 = [], 0.0, 0
        for (p0, p1), c in zip(pauses, cuts): groups.append((w0, c + 1, a0, p0)); w0, a0 = c + 1, p1
        groups.append((w0, len(words), a0, dur))
    else:
        groups = [(0, len(words), 0.0, dur)]
    out = []
    for g0, g1, a0, a1 in groups:
        gw = [len(w) + 1.5 + (2.5 if w[-1] in ',;:' else 0) + (4 if w.endswith('.') else 0) for w in words[g0:g1]]; gt = sum(gw); acc = 0
        for wt in gw: out.append(a0 + (a1 - a0) * acc / gt); acc += wt
    return out

def prepare_lines(audio_mode):
    """Fills each line's audio, duration and word offsets."""
    for ln in LINES:
        words = ln['caption'].split(' '); b = base.get(ln['id'])
        use_kokoro = audio_mode == 'kokoro-all' or ln['audio'] == 'kokoro'
        if not use_kokoro:
            if not b: raise SystemExit(f"{ln['id']}: not in the baseline tour, so set \"audio\": \"kokoro\" and run narration.py")
            if b['caption'] != ln['caption']:
                raise SystemExit(f"{ln['id']}: the caption differs from the baseline tour (for example a new tour date), so its old audio no longer fits. "
                                 f"Set \"audio\": \"kokoro\" for it and run narration.py {ln['id']}")
            s, e = b['start'], b['end']; A = base_audio()
            seg = A[int((s - M['cut_pad_before_s']) * SR):int((e + M['cut_pad_after_s']) * SR)].copy()
            ln['clip'], ln['clip_lead'], ln['dur'], ln['offsets'] = seg, M['cut_pad_before_s'], e - s, b['words']
        else:
            f = os.path.join(NARR, ln['id'] + '.wav')
            if not os.path.exists(f): raise SystemExit(f"{ln['id']}: no narration yet, run: python narration.py {ln['id']}")
            x = read_wav(f); nz = np.nonzero(np.abs(x) > 300)[0]; x = x[max(0, nz[0] - SR // 100): nz[-1] + SR // 100]
            ln['clip'], ln['clip_lead'], ln['dur'] = x, 0.0, len(x) / SR
            same = b and b['spoken'] == spoken_text(ln, cfg) and abs((b['end'] - b['start']) - ln['dur']) < 0.15
            ln['offsets'] = b['words'] if same else pause_anchored(words, x, ln['dur'])
        if not use_kokoro:   # short fades at the cut points of baseline clips
            n = int(M['fade_ms'] / 1000 * SR); ln['clip'][:n] *= np.linspace(0, 1, n); ln['clip'][-n:] *= np.linspace(1, 0, n)

def layout_timeline():
    """Chapter by chapter: lines start 0.5 s into a chapter; gaps between lines follow the baseline where both lines
    are next to each other there, otherwise 1.3 s after a chapter's first line and 0.4 s elsewhere; 0.8 s ends a chapter."""
    t, chap_start = 0.0, {}
    ids = [l['id'] for l in base_doc['lines']]
    for ci, chap in enumerate(ORDER):
        lines = [l for l in LINES if l['chapter'] == chap]
        if not lines: continue
        chap_start[chap] = t
        x = t + TM['chapter_lead_s']
        for i, ln in enumerate(lines):
            ln['start'] = round(x, 3); ln['end'] = round(x + ln['dur'], 3)
            if i + 1 < len(lines):
                nx = lines[i + 1]
                if ln['id'] in base and nx['id'] in base and ids.index(nx['id']) == ids.index(ln['id']) + 1:
                    gap = base[nx['id']]['start'] - base[ln['id']]['end']
                else:
                    gap = TM['gap_after_first_line_s'] if i == 0 else TM['gap_s']
                x = ln['end'] + gap
        t = round(lines[-1]['end'] + TM['chapter_tail_s'], 3)
    return chap_start, t

# ── drawing
F = lambda w, s: ImageFont.truetype(os.path.join(WORK, 'fonts', f'Inter-{w}.ttf'), s)
BG, WHITE, GREY, AMBER, BOX, BOXTXT, LAB = (13, 26, 45), (255, 255, 255), (148, 161, 187), (242, 186, 72), (253, 180, 0), (25, 24, 29), (157, 171, 194)
MAXW = 1160
def norm(w): return re.sub(r'[^\w$*]+', '', w).lower()

def beats_for(ln):
    words = ln['caption'].split(' '); idx, kw, out = -1, set(), []
    for bi, b in enumerate(ln['beats']):
        if b['on'] is None: wi = 0
        else:
            nt = norm(b['on'])
            try: wi = next(j for j in range(idx + 1, len(words)) if norm(words[j]) == nt)
            except StopIteration: raise SystemExit(f"{ln['id']}: beat word {b['on']!r} not found in the caption after word {idx}")
            kw.add(wi)
        idx = max(idx, wi); out.append((wi, bi))
    return out, kw

def chapter_label(chap):
    if chap in ('intro', 'end'): return CHN[chap].upper()
    n = [k for k in ORDER if k not in ('intro', 'end')]
    return f'{CHN[chap].upper()}  ·  {n.index(chap) + 1} OF {len(n)}'

def snap_label(m):
    if not m or 'filters' not in m: return ''
    f = m['filters']
    src = 'Philadelphia-area collection' if f['source'].startswith('Philadelphia') else 'Jooble (weekly collection)' if f['source'].startswith('Jooble') else f['source']
    cty = 'all five counties' if len(f['counties']) == 5 else ', '.join(f['counties'])
    parts = [src, cty, f['window'].lower(), f['field'].lower()]
    if f['skill'] and not f['skill'].lower().startswith('any'): parts.append(f['skill'])
    if f['pay'] and f['pay'].lower() != 'any': parts.append(f['pay'])
    parts.append(f['min'])
    return f"Figures: snapshot captured {cfg['snapshot']['date']} · " + ' · '.join(parts)

class Painter:
    def __init__(self):
        self.fCap, self.fLab, self.fSnap = F(500, 28), F(600, 14), F(500, 13); self.bands = {}; self.imgs = {}
    def layout(self, words):
        sp = self.fCap.getlength(' '); rows, cur, cw = [], [], 0
        for i, w in enumerate(words):
            wl = self.fCap.getlength(w)
            if cur and cw + sp + wl > MAXW: rows.append(cur); cur, cw = [], 0
            cw = cw + (sp if cur else 0) + wl; cur.append(i)
        rows.append(cur); return rows
    def band(self, ln, wi, m):
        key = (ln['id'], wi, snap_label(m))
        if key in self.bands: return self.bands[key]
        words = ln['caption'].split(' '); im = Image.new('RGB', (W, H - PH), BG); d = ImageDraw.Draw(im)
        d.text((60, 12), chapter_label(ln['chapter']), font=self.fLab, fill=LAB)
        if key[2]: d.text((W - 60 - self.fSnap.getlength(key[2]), 13), key[2], font=self.fSnap, fill=LAB)
        rows = self.layout(words); page = 0
        for r in range(len(rows)):
            if wi in rows[r]: page = r // 2
        shown = rows[page * 2: page * 2 + 2]; ys = [51] if len(shown) == 1 else [51, 89]; sp = self.fCap.getlength(' ')
        for row, y in zip(shown, ys):
            x = (W - (sum(self.fCap.getlength(words[i]) for i in row) + sp * (len(row) - 1))) / 2
            for i in row:
                w = words[i]; wl = self.fCap.getlength(w)
                if i == wi: d.rounded_rectangle((x - 6, y - 19, x + wl + 6, y + 17), 6, fill=BOX); col = BOXTXT
                elif i in ln['kw']: col = AMBER
                elif i < wi: col = WHITE
                else: col = GREY
                d.text((x, y), w, font=self.fCap, fill=col, anchor='lm'); x += wl + sp
        self.bands[key] = im; return im
    def card(self, kind):
        im = Image.new('RGB', (W, PH), (19, 40, 77)); d = ImageDraw.Draw(im)
        if kind == 'title':
            d.text((W / 2, 278), 'Greater Philadelphia: highest-paying jobs', font=F(700, 46), fill=WHITE, anchor='mm')
            d.text((W / 2, 341), 'A guided tour of the page', font=F(400, 30), fill=(201, 214, 234), anchor='mm')
            d.text((W / 2, 395), f"Recorded {cfg['tour_date']}. Numbers on the live page update as postings are collected.", font=F(400, 22), fill=LAB, anchor='mm')
        else:
            d.text((W / 2, 278), "That's the tour", font=F(700, 46), fill=WHITE, anchor='mm')
            d.text((W / 2, 328), 'Press How to read this chart, or Listen, on any tab', font=F(400, 28), fill=(201, 214, 234), anchor='mm')
            d.text((W / 2, 380), 'rpp5069-cpu.github.io/job-pipeline/philly.html', font=F(400, 22), fill=LAB, anchor='mm')
        return im
    def page(self, m):
        if m['id'] not in self.imgs:
            if m.get('card'): self.imgs[m['id']] = self.card(m['card'])
            else:
                f = os.path.join(STILLS, m['id'] + '.png')
                if not os.path.exists(f): raise SystemExit(f"missing still {m['id']}: run node capture.js")
                self.imgs[m['id']] = Image.open(f).convert('RGB').resize((W, PH))
        return self.imgs[m['id']]

def events_for(lines, meta):
    ev = []
    for k, ln in enumerate(lines):
        for wi, bi in ln['beatw']:
            m = meta.get(f"{ln['id']}__b{bi}")
            if m is None: raise SystemExit(f"missing still {ln['id']}__b{bi}: run node capture.js {ln['chapter']}")
            if wi == 0 and bi == 0: tt = max(lines[k - 1]['end'] + 0.1, ln['start'] - 0.4) if k else ln['start'] - 0.4
            else: tt = ln['words'][wi][1] - 0.15
            ev.append((tt, m))
    return ev

def render_video(lines, t0, t1, path):
    """Renders [t0, t1) of the tour timeline (frames only) for the given lines."""
    meta = json.load(open(os.path.join(STILLS, 'meta.json'))); P = Painter(); ev = events_for(lines, meta)
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-c:v', V['codec'], '-preset', V['preset'], '-crf', str(V['crf']), '-pix_fmt', 'yuv420p', path], stdin=subprocess.PIPE)
    f0, f1 = round(t0 * FPS), round(t1 * FPS); ei, li = 0, 0
    for fr in range(f0, f1):
        tt = fr / FPS
        while ei + 1 < len(ev) and ev[ei + 1][0] <= tt: ei += 1
        cur = ev[ei]; img = P.page(cur[1])
        if ei > 0 and 0 <= tt - cur[0] < V['crossfade_s']: img = Image.blend(P.page(ev[ei - 1][1]), img, (tt - cur[0]) / V['crossfade_s'])
        while li + 1 < len(lines) and lines[li + 1]['start'] - 0.2 <= tt: li += 1
        ln = lines[li]; wi = 0
        for j, (w, wt) in enumerate(ln['words']):
            if wt <= tt: wi = j
        if tt > ln['end'] + 0.05: wi = len(ln['words'])
        frame = Image.new('RGB', (W, H)); frame.paste(img, (0, 0)); frame.paste(P.band(ln, wi, cur[1]), (0, PH))
        p.stdin.write(frame.tobytes())
    p.stdin.close(); p.wait()

def mix_audio(lines, t0, t1):
    track = np.zeros(int(round((t1 - t0) * SR)) + SR, np.float32)
    for ln in lines:
        p0 = int(round((ln['start'] - ln['clip_lead'] - t0) * SR)); c = ln['clip']
        track[p0:p0 + len(c)] += c
    return np.clip(track[:int(round((t1 - t0) * SR))], -32768, 32767).astype(np.int16)

def write_wav(path, a):
    with wave.open(path, 'wb') as o: o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR); o.writeframes(a.tobytes())

def ts(x): return f'{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}'

def write_sidecars(chap_start, total):
    with open(os.path.join(OUT, 'philly-walkthrough.en.vtt'), 'w') as o:
        o.write('WEBVTT\n\n')
        for i, ln in enumerate(LINES, 1): o.write(f"{i}\n{ts(ln['start'])} --> {ts(ln['end'])}\n{ln['caption']}\n\n")
    keys = [k for k in ORDER if k in chap_start]
    with open(os.path.join(OUT, 'philly-walkthrough.chapters.vtt'), 'w') as o:
        o.write('WEBVTT\n\n')
        for j, k in enumerate(keys): o.write(f"{k}\n{ts(chap_start[k])} --> {ts(chap_start[keys[j + 1]] if j + 1 < len(keys) else total)}\n{CHN[k]}\n\n")
    json.dump({k: round(chap_start[k], 2) for k in keys if k != 'end'}, open(os.path.join(OUT, 'chapters.json'), 'w'))
    json.dump({'note': f"Timings of the tour in dashboard/media/philly-walkthrough.mp4 (tour date {cfg['tour_date']}). Line audio marked \"baseline\" in script.json is cut from that MP4 at these times; words are offsets from the line start.",
               'total': total, 'lines': [{'id': l['id'], 'chapter': l['chapter'], 'caption': l['caption'], 'spoken': spoken_text(l, cfg), 'start': l['start'], 'end': l['end'],
                                          'words': [round(t - l['start'], 3) for _, t in l['words']]} for l in LINES]},
              open(os.path.join(OUT, 'timeline.json'), 'w'), indent=1, ensure_ascii=False)

def mux(video, audio_wav, out):
    run('ffmpeg', '-v', 'error', '-y', '-i', video, '-i', audio_wav, '-i', os.path.join(OUT, 'philly-walkthrough.en.vtt'),
        '-map', '0:v', '-map', '1:a', '-map', '2:s', '-c:v', 'copy', '-c:a', M['audio_codec'], '-b:a', M['audio_bitrate'], '-c:s', 'mov_text',
        '-metadata', 'title=Greater Philadelphia jobs page: guided tour', '-metadata:s:s:0', 'language=eng', '-metadata:s:a:0', 'language=eng',
        '-movflags', '+faststart', out)

def install():
    media = os.path.join(ROOT, 'dashboard', 'media')
    for f in ('philly-walkthrough.mp4', 'philly-walkthrough.en.vtt', 'philly-walkthrough.chapters.vtt'): shutil.copy(os.path.join(OUT, f), os.path.join(media, f))
    p = os.path.join(ROOT, 'dashboard', 'philly.html'); s = open(p, encoding='utf-8').read()
    ch = json.load(open(os.path.join(OUT, 'chapters.json')))
    names = {k: ('Entry vs. senior' if k == 'levels' else n) for k, n in CH if k != 'end'}
    s, n1 = re.subn(r'var TOUR_CHAPTERS = \{[^}]*\};', 'var TOUR_CHAPTERS = ' + json.dumps(ch, separators=(', ', ': ')) + ';', s)
    s, n2 = re.subn(r'var TOUR_NAMES = \{[^}]*\};', 'var TOUR_NAMES = ' + json.dumps(names, separators=(', ', ': ')) + ';', s)
    s, n3 = re.subn(r'Recorded on [A-Z][a-z]+ \d{1,2}, \d{4}\.', f"Recorded on {cfg['tour_date']}.", s)
    tl = json.load(open(os.path.join(OUT, 'timeline.json'), encoding='utf-8'))   # the narrator menu needs the length and sentence starts
    s, n4 = re.subn(r'var TOUR_DUR = [0-9.]+;', f"var TOUR_DUR = {tl['total']};", s)
    s, n5 = re.subn(r'var TOUR_MARKS = \[[^\]]*\];', 'var TOUR_MARKS = ' + json.dumps([l['start'] for l in tl['lines']]) + ';', s)
    assert n1 == n2 == n3 == n4 == n5 == 1, (n1, n2, n3, n4, n5)
    open(p, 'w', encoding='utf-8').write(s)
    shutil.copy(os.path.join(OUT, 'timeline.json'), os.path.join(ROOT, cfg['baseline']['timeline']))
    print('installed: dashboard/media/philly-walkthrough.*, chapter times and date in dashboard/philly.html, new baseline_timeline.json')

def main(argv):
    mode = argv[0] if argv else 'full'; args = [a for a in argv[1:] if not a.startswith('--')]
    audio_mode = 'kokoro-all' if '--audio' in argv and argv[argv.index('--audio') + 1] == 'kokoro-all' else 'script'
    if audio_mode == 'kokoro-all': args = [a for a in args if a != 'kokoro-all']
    for a in args:
        if a not in ORDER: raise SystemExit(f'unknown chapter {a}; chapters: {", ".join(ORDER)}')
    prepare_lines(audio_mode)
    chap_start, total = layout_timeline()
    for ln in LINES:
        ln['words'] = [(w, ln['start'] + o) for w, o in zip(ln['caption'].split(' '), ln['offsets'])]
        ln['beatw'], ln['kw'] = beats_for(ln)
    keys = [k for k in ORDER if k in chap_start]; end_of = {k: (chap_start[keys[j + 1]] if j + 1 < len(keys) else total) for j, k in enumerate(keys)}
    write_sidecars(chap_start, total)
    vid, wav, final = os.path.join(OUT, 'video.mp4'), os.path.join(OUT, 'narration.wav'), os.path.join(OUT, 'philly-walkthrough.mp4')
    if mode == 'segment':
        (c,) = args; lines = [l for l in LINES if l['chapter'] == c]
        render_video(lines, chap_start[c], end_of[c], vid); write_wav(wav, mix_audio(lines, chap_start[c], end_of[c]))
        run('ffmpeg', '-v', 'error', '-y', '-i', vid, '-i', wav, '-c:v', 'copy', '-c:a', M['audio_codec'], '-b:a', M['audio_bitrate'], os.path.join(OUT, f'segment-{c}.mp4'))
        print(f'segment {c}: {ts(chap_start[c])} to {ts(end_of[c])} -> work/out/segment-{c}.mp4')
    elif mode == 'full':
        render_video(LINES, 0, total, vid); write_wav(wav, mix_audio(LINES, 0, total)); mux(vid, wav, final)
        print(f'full tour {ts(total)} -> work/out/philly-walkthrough.mp4')
    elif mode == 'chapter':
        # baseline picture and sound for untouched chapters, new renders for the rest, joined in order
        bl = {l['id']: l for l in base_doc['lines']}; parts, auds = [], []
        bstart = {}
        for c in ORDER:
            ls = [l for l in base_doc['lines'] if l['chapter'] == c]
            if ls: bstart[c] = 0.0 if c == ORDER[0] else round(ls[0]['start'] - TM['chapter_lead_s'], 3)
        bkeys = [k for k in ORDER if k in bstart]; bend = {k: (bstart[bkeys[j + 1]] if j + 1 < len(bkeys) else base_doc['total']) for j, k in enumerate(bkeys)}
        A = base_audio()
        for c in keys:
            seg = os.path.join(OUT, f'part-{c}.mp4')
            if c in args or c not in bstart:
                lines = [l for l in LINES if l['chapter'] == c]
                render_video(lines, chap_start[c], end_of[c], seg); auds.append(mix_audio(lines, chap_start[c], end_of[c]))
            else:
                if abs((bend[c] - bstart[c]) - (end_of[c] - chap_start[c])) > 0.01: raise SystemExit(f'{c} changed length but was not listed for replacement')
                # cut by whole frames (the same frame grid the renders use), so picture and sound stay in step
                fa, fb = round(bstart[c] * FPS), round(bend[c] * FPS)
                run('ffmpeg', '-v', 'error', '-y', '-ss', f'{fa / FPS:.6f}', '-i', BASE_MP4, '-frames:v', str(fb - fa), '-map', '0:v', '-an',
                    '-c:v', V['codec'], '-preset', V['preset'], '-crf', str(V['crf']), '-pix_fmt', 'yuv420p', '-r', str(FPS), seg)
                auds.append(A[int(round(bstart[c] * SR)):int(round(bend[c] * SR))].astype(np.int16))
            parts.append(seg)
        with open(os.path.join(OUT, 'parts.txt'), 'w') as o: o.writelines(f"file '{p}'\n" for p in parts)
        run('ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', os.path.join(OUT, 'parts.txt'), '-c', 'copy', vid)
        write_wav(wav, np.concatenate(auds)); mux(vid, wav, final)
        for p in parts: os.remove(p)
        print(f'replaced {", ".join(args)}; full tour {ts(total)} -> work/out/philly-walkthrough.mp4')
    else:
        raise SystemExit(__doc__)
    for f in (vid, wav):
        if os.path.exists(f): os.remove(f)
    if '--install' in argv:
        if mode == 'segment': raise SystemExit('a segment cannot be installed')
        install()

if __name__ == '__main__':
    main(sys.argv[1:])
