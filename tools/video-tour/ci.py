"""Checks and helpers for the tour refresh workflow (.github/workflows/tour-refresh.yml).

    python tools/video-tour/ci.py skip-check BEFORE AFTER      exit 0 and print skip=true/false for $GITHUB_OUTPUT
    python tools/video-tour/ci.py prepare KIT SNAPSHOT DATE    point KIT at a gh-pages commit and mark edited lines for narration
    python tools/video-tour/ci.py capture KIT                  run capture.js; fail if a highlight is missing or the page errors
    python tools/video-tour/ci.py check KIT                    check the built tour (work/out) against script.json and config.json
    python tools/video-tour/ci.py grid KIT OUTDIR              frame grids of work/out/<tour>.mp4, one frame every 4 seconds
    python tools/video-tour/ci.py verify KIT                   verify_player.js at desktop and phone widths
    python tools/video-tour/ci.py finish KIT                   after --install: set every line back to "audio": "baseline"

KIT is philly or national. Each step writes its findings to qa/<kit>.md and qa/<kit>.json (repository root), so the
workflow can show them in the run summary and upload them, and exits non-zero when something needs fixing.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
QA = os.path.join(ROOT, 'qa')
TOUR = {'philly': 'philly-walkthrough', 'national': 'dashboard-walkthrough'}
PAGES = ('dashboard/philly.html', 'dashboard/index.html')
# Lines in the pages that the tour kits write themselves (build.py --install). A push that changes only these
# (committing a reviewed tour) does not need another rebuild.
TOUR_MANAGED = re.compile(r'var (TOUR_CHAPTERS|TOUR_NAMES|VT_CHAPTERS|VT_NAMES) = \{|Recorded on [A-Z][a-z]+ \d{1,2}, \d{4}\.')


def kit_dir(kit): return os.path.join(HERE, kit)
def load(p): return json.load(open(p, encoding='utf-8'))
def save(p, d):
    """Write JSON the way the kits' files are laid out, keeping the file's own final newline (or lack of one)."""
    nl = not os.path.exists(p) or open(p, 'rb').read().endswith(b'\n')
    open(p, 'w', encoding='utf-8').write(json.dumps(d, indent=1 if p.endswith('script.json') else 2, ensure_ascii=False) + ('\n' if nl else ''))


class Report:
    def __init__(self, kit):
        self.kit, self.path = kit, os.path.join(QA, kit + '.json'); os.makedirs(QA, exist_ok=True)
        self.d = load(self.path) if os.path.exists(self.path) else {'kit': kit, 'steps': []}
    def step(self, name, ok, details):
        self.d['steps'] = [s for s in self.d['steps'] if s['name'] != name] + [{'name': name, 'ok': ok, 'details': details}]
        save(self.path, self.d)
        title = {'philly': 'Greater Philadelphia tour', 'national': 'National dashboard tour'}[self.kit]
        md = [f'### {title}', '']
        for s in self.d['steps']:
            md.append(f"- **{s['name']}:** {'passed' if s['ok'] else 'NEEDS FIXING'}")
            md += [f'  - {x}' for x in s['details']]
        open(os.path.join(QA, self.kit + '.md'), 'w', encoding='utf-8').write('\n'.join(md) + '\n')
        print('\n'.join(md))
        if not ok: sys.exit(1)


def skip_check(before, after):
    """skip=true when the push changed the dashboard pages only in the lines the tour kits write."""
    if not before or set(before) == {'0'}:
        print('skip=false'); return
    diff = subprocess.run(['git', 'diff', '--unified=0', before, after, '--', *PAGES], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    changed = [l for l in diff.splitlines() if l[:1] in '+-' and not l.startswith(('+++', '---'))]
    other = [l for l in changed if not TOUR_MANAGED.search(l)]
    print('skip=' + ('true' if changed and not other else 'false'))


def prepare(kit, snapshot, date):
    """Snapshot and tour date for this rebuild; "kokoro" for every line whose caption or spoken text differs from the
    installed tour (baseline_timeline.json), "baseline" (reuse its audio) for the rest."""
    k = kit_dir(kit); cp = os.path.join(k, 'config.json'); txt = open(cp, encoding='utf-8').read()
    # change only these three values, so the file's layout (and its diff) stays as it is
    txt, n1 = re.subn(r'("tour_date":\s*)"[^"]*"', lambda m: m.group(1) + json.dumps(date), txt, count=1)
    txt, n2 = re.subn(r'("snapshot":\s*\{[^}]*?"date":\s*)"[^"]*"', lambda m: m.group(1) + json.dumps(date), txt, count=1)
    txt, n3 = re.subn(r'("gh_pages_commit":\s*)"[0-9a-f]*"', lambda m: m.group(1) + json.dumps(snapshot), txt, count=1)
    assert n1 == n2 == n3 == 1, f'{cp}: tour_date, snapshot.date or snapshot.gh_pages_commit not found'
    open(cp, 'w', encoding='utf-8').write(txt); cfg = load(cp)
    script = load(os.path.join(k, 'script.json'))
    base = {l['id']: l for l in load(os.path.join(ROOT, cfg['baseline']['timeline']))['lines']}
    def spoken(l):   # same rule as common.spoken_text
        if l.get('spoken'): return l['spoken'].replace('{tour_date}', date)
        t = l['caption'].replace('{tour_date}', date)
        for a, b in cfg['substitutions']: t = t.replace(a, b)
        return t
    new = []
    for l in script['lines']:
        b = base.get(l['id']); cap = l['caption'].replace('{tour_date}', date)
        fresh = not b or b['caption'] != cap or b['spoken'] != spoken(l)
        l['audio'] = 'kokoro' if fresh else 'baseline'
        if fresh:
            undated = lambda t: re.sub(r'[A-Z][a-z]+ \d{1,2}, \d{4}', 'DATE', t)
            why = 'new line' if not b else 'tour date' if '{tour_date}' in l['caption'] and undated(b['caption']) == undated(cap) else 'caption or spoken text edited'
            new.append(f"{l['id']} ({why})")
    save(os.path.join(k, 'script.json'), script)
    Report(kit).step('Snapshot and narration', True, [f'Footage from gh-pages `{snapshot[:7]}`, tour date {date}.',
        f"New narration for {len(new)} line(s): {', '.join(new) if new else 'none'}. The other {len(script['lines']) - len(new)} lines reuse their audio from the installed tour."])


def capture(kit):
    p = subprocess.run(['node', 'capture.js'], cwd=kit_dir(kit), capture_output=True, text=True)
    log = p.stdout + p.stderr
    open(os.path.join(QA, kit + '-capture.log'), 'w', encoding='utf-8').write(log)
    warns = re.findall(r'WARN nothing to highlight (\S+) (.+)', log)
    errors = sorted(set(re.findall(r'PAGE ERROR (.+)', log)))
    m = re.search(r'captured (\d+) beats', log)
    details = []
    for beat, spec in warns:
        line, b = beat.split('__b')
        details.append(f'Missing highlight: line `{line}`, beat {b} looks for `{spec}`, which is not on the page. Fix that beat in tools/video-tour/{kit}/script.json.')
    details += [f'Page error while capturing: {e}' for e in errors]
    if p.returncode: details.append('capture.js stopped: ' + log.strip().splitlines()[-1][:300] if log.strip() else 'capture.js stopped')
    ok = p.returncode == 0 and not warns and not errors
    if ok: details.append(f'All {m.group(1) if m else "?"} beats captured; every highlight found its part of the page.')
    Report(kit).step('Footage', ok, details)


def probe(path):
    out = subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-show_entries', 'stream=codec_type,codec_name,width,height,r_frame_rate,nb_read_packets,sample_rate,channels:format=duration',
                          '-of', 'json', path], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def check(kit):
    """The built tour keeps the approved format, and every line's audio fits its caption."""
    k = kit_dir(kit); cfg = load(os.path.join(k, 'config.json')); V, M = cfg['video'], cfg['mix']
    out = os.path.join(k, 'work', 'out'); mp4 = os.path.join(out, TOUR[kit] + '.mp4')
    tl = load(os.path.join(out, 'timeline.json')); script = load(os.path.join(k, 'script.json'))
    bad, details = [], []
    info = probe(mp4); streams = {s['codec_type']: s for s in info['streams']}; v, a = streams.get('video', {}), streams.get('audio', {})
    dur = float(info['format']['duration']); frames = int(v.get('nb_read_packets', 0))
    if (v.get('width'), v.get('height'), v.get('r_frame_rate')) != (V['width'], V['height'], f"{V['fps']}/1"):
        bad.append(f"Video format is {v.get('width')}x{v.get('height')} at {v.get('r_frame_rate')}, not {V['width']}x{V['height']} at {V['fps']} fps.")
    if abs(frames - round(tl['total'] * V['fps'])) > 1:
        bad.append(f"The video has {frames} frames; the timeline ({tl['total']} s) needs {round(tl['total'] * V['fps'])}.")
    if int(a.get('sample_rate', 0)) != M['sample_rate'] or a.get('codec_name') != M['audio_codec']:
        bad.append(f"Audio is {a.get('codec_name')} at {a.get('sample_rate')} Hz, not {M['audio_codec']} at {M['sample_rate']} Hz.")
    vol = subprocess.run(['ffmpeg', '-v', 'info', '-i', mp4, '-af', 'volumedetect', '-vn', '-f', 'null', '-'], capture_output=True, text=True).stderr
    mv = float(re.search(r'mean_volume: (-?[\d.]+) dB', vol).group(1))
    if not -25.5 <= mv <= -21.5: bad.append(f'Mean volume is {mv} dB; the approved tours sit near -23.5 dB.')
    # captions: what viewers read must be the script's captions, in order
    date = cfg['tour_date']; want = [l['caption'].replace('{tour_date}', date) for l in script['lines']]
    vtt = open(os.path.join(out, TOUR[kit] + '.en.vtt'), encoding='utf-8').read().split('\n\n')[1:]
    cues = [c.split('\n', 2)[2].strip() for c in vtt if c.strip()]
    for i, (c, w) in enumerate(zip(cues, want)):
        if c != w: bad.append(f"Caption {i + 1} (`{script['lines'][i]['id']}`) reads differently from script.json.")
    if len(cues) != len(want): bad.append(f'{len(cues)} captions for {len(want)} script lines.')
    # narration: each line's audio is the one for its caption, and its length fits the words
    cps = cfg['timing']['chars_per_second']
    for l, t in zip(script['lines'], tl['lines']):
        if t['id'] != l['id'] or t['caption'] != l['caption'].replace('{tour_date}', date):
            bad.append(f"`{l['id']}`: the audio placed for this line belongs to another caption."); continue
        n = t['end'] - t['start']; expect = len(t['spoken']) / cps
        if not 0.6 <= n / expect <= 1.6:
            bad.append(f"`{l['id']}`: its audio lasts {n:.1f} s, but the caption should take about {expect:.1f} s. Listen to it and regenerate it (python narration.py {l['id']}).")
    if not bad:
        m, s = divmod(tl['total'], 60)
        details.append(f"{int(m)}:{s:04.1f} long, {len(script['lines'])} lines in {len({l['chapter'] for l in script['lines']})} chapters, "
                       f"{V['width']}x{V['height']} at {V['fps']} fps ({frames} frames), {M['audio_codec']} {M['sample_rate']} Hz, mean volume {mv} dB.")
        details.append('Every caption matches script.json, and every line\'s audio is the one made for its caption.')
    Report(kit).step('Video, captions and narration', not bad, bad + details)


def grid(kit, outdir):
    from PIL import Image, ImageDraw
    k = kit_dir(kit); mp4 = os.path.join(k, 'work', 'out', TOUR[kit] + '.mp4'); tmp = os.path.join(k, 'work', 'grid')
    os.makedirs(tmp, exist_ok=True); os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(tmp): os.remove(os.path.join(tmp, f))
    subprocess.run(['ffmpeg', '-v', 'error', '-i', mp4, '-vf', 'fps=1/4,scale=320:208', '-q:v', '4', os.path.join(tmp, '%03d.jpg')], check=True)
    fs = sorted(os.listdir(tmp)); cols, per = 8, 64
    for p in range(0, len(fs), per):
        ch = fs[p:p + per]; rows = (len(ch) + cols - 1) // cols
        S = Image.new('RGB', (cols * 320, rows * 222), 'white'); d = ImageDraw.Draw(S)
        for i, f in enumerate(ch):
            x, y = (i % cols) * 320, (i // cols) * 222; S.paste(Image.open(os.path.join(tmp, f)), (x, y + 14)); t = (p + i) * 4
            d.text((x + 2, y), f'{t // 60}:{t % 60:02d}', fill='black')
        S.save(os.path.join(outdir, f'{kit}-frames-{p // per + 1}.jpg'), quality=82)
    print(f'{kit}: {len(fs)} frames in {(len(fs) + per - 1) // per} grid(s)')


def verify(kit):
    """verify_player.js at desktop and phone widths, on the working copy laid over the snapshot site."""
    p = subprocess.run(['node', 'verify_player.js'], cwd=kit_dir(kit), capture_output=True, text=True)
    log = p.stdout + p.stderr; open(os.path.join(QA, kit + '-player.log'), 'w', encoding='utf-8').write(log)
    fails, width = [], ''
    for line in log.splitlines():
        if line.startswith(('desktop ', 'phone ')): width = line.split()[0]
        if line.strip().startswith('FAIL'): fails.append(f'{width}: {line.strip()[5:]}')
    ok = p.returncode == 0 and not fails
    if not ok and not fails: fails.append('verify_player.js stopped: ' + (log.strip().splitlines() or ['no output'])[-1][:300])
    Report(kit).step('Player (desktop and phone)', ok, fails or [f"All {log.count('  pass ')} checks passed at desktop and phone widths."])


def finish(kit):
    p = os.path.join(kit_dir(kit), 'script.json'); s = load(p)
    for l in s['lines']: l['audio'] = 'baseline'
    save(p, s)


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    {'skip-check': skip_check, 'prepare': prepare, 'capture': capture, 'check': check, 'grid': grid, 'verify': verify, 'finish': finish}[cmd](*args)
