"""One-time setup for a fresh checkout (run from this folder after `npm ci` and `pip install -r requirements.txt`).

    python setup.py

1. Downloads the Kokoro v1.0 model files into work/models and checks their SHA-256.
2. Converts the Inter font (from node_modules/@fontsource/inter) to TTF in work/fonts, for the caption band.
3. Extracts the dashboard snapshot (the gh-pages commit in config.json) into work/site, for capture.js.
Needs git and ffmpeg on PATH. Nothing here needs a password or key.
"""
import hashlib, io, os, subprocess, tarfile, urllib.request
from common import KIT, ROOT, WORK, load_config

SHA256 = {
    'kokoro-v1.0.onnx': '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5',
    'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
}

def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def models(cfg):
    d = os.path.join(WORK, 'models'); os.makedirs(d, exist_ok=True)
    for name in (cfg['voice']['model'], cfg['voice']['voices']):
        p = os.path.join(d, name)
        if not os.path.exists(p) or sha(p) != SHA256[name]:
            print('downloading', name); urllib.request.urlretrieve(cfg['voice']['models_url'] + name, p)
        if sha(p) != SHA256[name]: raise SystemExit(f'{name}: checksum does not match; delete it and run setup again')
        print('ok', name)

def fonts():
    from fontTools.ttLib import TTFont
    d = os.path.join(WORK, 'fonts'); os.makedirs(d, exist_ok=True)
    src = os.path.join(KIT, 'node_modules', '@fontsource', 'inter', 'files')
    for w in (400, 500, 600, 700):
        f = TTFont(os.path.join(src, f'inter-latin-{w}-normal.woff')); f.flavor = None; f.save(os.path.join(d, f'Inter-{w}.ttf'))
    print('ok fonts')

def site(cfg):
    commit = cfg['snapshot']['gh_pages_commit']
    have = subprocess.run(['git', 'cat-file', '-e', commit + '^{commit}'], cwd=ROOT).returncode == 0
    if not have: subprocess.run(['git', 'fetch', 'origin', 'gh-pages'], cwd=ROOT, check=True)
    tar = subprocess.run(['git', 'archive', commit], cwd=ROOT, check=True, capture_output=True).stdout
    d = os.path.join(WORK, 'site'); os.makedirs(d, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(d, members=[m for m in t.getmembers() if not m.name.endswith('.ipynb')], filter='data')
    print('ok snapshot', commit[:7], '->', d)

if __name__ == '__main__':
    cfg = load_config(); models(cfg); fonts(); site(cfg)
