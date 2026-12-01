"""Download every weekly MASTER_*.json data release of rpp5069-cpu/job-pipeline (public; no token needed).

  python fetch_releases.py <out_dir>

Files already present with the right size are skipped. Prints one line per release.
"""
import json, os, sys, urllib.request

OUT = sys.argv[1] if len(sys.argv) > 1 else 'releases'
REPO = 'rpp5069-cpu/job-pipeline'
os.makedirs(OUT, exist_ok=True)

def get(url, accept='application/vnd.github+json'):
    req = urllib.request.Request(url, headers={'Accept': accept, 'User-Agent': 'codit-fetch'})
    tok = os.environ.get('GITHUB_TOKEN')
    if tok: req.add_header('Authorization', f'Bearer {tok}')
    return urllib.request.urlopen(req, timeout=120)

releases, page = [], 1
while True:
    batch = json.load(get(f'https://api.github.com/repos/{REPO}/releases?per_page=100&page={page}'))
    if not batch: break
    releases += batch; page += 1
n = 0
for rel in releases:
    for a in rel['assets']:
        if not (a['name'].startswith('MASTER_') and a['name'].endswith('.json')): continue
        path = os.path.join(OUT, a['name'])
        if os.path.exists(path) and os.path.getsize(path) == a['size']: n += 1; continue
        with get(a['browser_download_url'], accept='application/octet-stream') as r, open(path, 'wb') as fh:
            fh.write(r.read())
        ok = os.path.getsize(path) == a['size']; n += ok
        print(f"{rel['tag_name']}  {a['name']}  {a['size']:,} bytes  {'ok' if ok else 'SIZE MISMATCH'}")
print(f'{n} release files in {OUT}')
