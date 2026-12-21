"""Build the dashboard's cumulative dataset: every posting seen in any weekly release since June 2026.

    python scripts/build_cumulative.py OUT.json [--previous PREV.json] [--releases-dir DIR]

- Without --releases-dir, MASTER_*.json assets are downloaded from this repo's GitHub releases
  (needs GITHUB_TOKEN or GH_TOKEN in the environment). With --previous, only releases that are
  not already listed in PREV.json's metadata are downloaded, so a weekly run fetches one file.
- One record per hash_id (title|company|location). The first-seen version is kept, plus
  first_seen / last_seen collection dates (YYYY-MM-DD) and the number of releases it appeared in.
- O*NET skills are re-mapped with the word-boundary mapper (analysis/onet_map_v4.py), so labels are
  consistent across releases collected before and after the mapper fix.
- Technical skills (required_skills) are repaired with scripts/skills_v2.py: substring-prone terms
  (R, Go, RAG, Excel, ...) are recomputed with word-boundary rules; other stored labels are kept.
- Locations written by the old notebook parser are repaired with scripts/locations.py (Washington, DC and
  Fort Washington, PA had been labelled Washington State; Michigan was left unabbreviated). The original
  value is kept in location_raw.
- degrees / exp_years record the degree and years of experience the description states
  (scripts/requirements_text.py); they are left out when it states none.
- Descriptions are dropped to keep the file small enough for the browser.
"""
import argparse, glob, json, os, re, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from domain_filter import is_outside  # noqa: E402
from locations import repair_location  # noqa: E402
from requirements_text import add_requirements, REQUIREMENTS_VERSION  # noqa: E402
REPO = os.environ.get('GITHUB_REPOSITORY', 'rpp5069-cpu/job-pipeline')
ns = {}
exec(open(os.path.join(HERE, '..', 'analysis', 'onet_map_v4.py')).read(), ns)
onet_match, MAPPER = ns['onet_match'], ns['ONET_MAPPER_VERSION']
sys.path.insert(0, HERE); import skills_v2
SKILLS = skills_v2.SKILLS_EXTRACTOR_VERSION

KEEP = ('hash_id', 'title', 'company', 'location', 'domain', 'era', 'posted_date', 'salary', 'job_url',
        'source', 'relevance_score', 'relevance_tier', 'required_skills')


def release_date(name):
    m = re.match(r'MASTER_(\d{4})(\d{2})(\d{2})_\d{4}\.json$', name)
    return f'{m[1]}-{m[2]}-{m[3]}' if m else None


def api(url, accept='application/vnd.github+json'):
    token = os.environ.get('GITHUB_TOKEN') or os.environ.get('GH_TOKEN')
    req = urllib.request.Request(url, headers={'Accept': accept, **({'Authorization': f'Bearer {token}'} if token else {})})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def release_assets():
    """{asset name: asset id} for every MASTER_*.json attached to a release."""
    out, page = {}, 1
    while True:
        rels = json.loads(api(f'https://api.github.com/repos/{REPO}/releases?per_page=100&page={page}'))
        if not rels: return out
        for rel in rels:
            for a in rel.get('assets', []):
                if release_date(a['name']): out[a['name']] = a['id']
        page += 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out'); ap.add_argument('--previous'); ap.add_argument('--releases-dir')
    a = ap.parse_args()

    recs, releases = {}, []
    if a.previous and os.path.exists(a.previous):
        prev = json.load(open(a.previous))
        pm = prev.get('metadata', {})
        if pm.get('onet_mapper') == MAPPER and pm.get('skills_extractor') == SKILLS \
                and pm.get('requirements') == REQUIREMENTS_VERSION:
            recs = {p['hash_id']: p for p in prev['postings']}
            releases = prev['metadata']['releases']
        else:
            print('Previous file used another mapper, skill or requirements extractor: rebuilding from all releases.')

    if a.releases_dir:
        todo = {os.path.basename(f): f for f in glob.glob(os.path.join(a.releases_dir, 'MASTER_*.json'))}
        load = lambda name: json.load(open(todo[name]))
    else:
        todo = release_assets()
        load = lambda name: json.loads(api(f'https://api.github.com/repos/{REPO}/releases/assets/{todo[name]}',
                                           'application/octet-stream'))
    new = sorted(n for n in todo if release_date(n) and n not in releases)
    if releases and new and new[0] < releases[-1]:
        print('An older release is missing from the previous file: rebuilding from all releases.')
        recs, releases, new = {}, [], sorted(n for n in todo if release_date(n))

    for name in new:
        day, added = release_date(name), 0
        for p in load(name).get('postings', []):
            h = p.get('hash_id')
            if not h: continue
            if h in recs:
                recs[h]['last_seen'] = day; recs[h]['weeks_seen'] += 1
                continue
            r = {k: p.get(k, '') for k in KEEP}
            r['required_skills'] = skills_v2.repair_stored(p.get('required_skills') or [], p.get('title') or '',
                                                           p.get('description') or '')
            r['onet_skills'] = sorted(onet_match(f"{p.get('title') or ''} {p.get('description') or ''} "
                                                 f"{' '.join(r['required_skills'])}"))
            add_requirements(r, f"{p.get('title') or ''} {p.get('description') or ''}")
            r.update(first_seen=day, last_seen=day, weeks_seen=1)
            recs[h] = r; added += 1
        releases.append(name)
        print(f'{name}: +{added:,} new postings ({len(recs):,} total)')

    # Drop titles that belong to other occupations (clinical, legal, trades, retail).
    # Applied to the final output so records from previous files are covered too.
    removed_outside_titles = [p['title'] for p in recs.values() if is_outside(p.get('title', ''))]
    recs = {h: p for h, p in recs.items() if not is_outside(p.get('title', ''))}
    if removed_outside_titles:
        import random
        sample_titles = random.sample(removed_outside_titles, min(30, len(removed_outside_titles)))
        print(f'is_outside filter: removed {len(removed_outside_titles)} postings')
        print('Sample removed titles:', sample_titles)
    else:
        print('is_outside filter: no postings removed')

    # Repair locations mislabelled by the old notebook parser (records from previous files too).
    repaired = 0
    for p in recs.values():
        loc = p.get('location') or ''
        fixed = repair_location(loc)
        if fixed != loc:
            p.setdefault('location_raw', p['location']); p['location'] = fixed; repaired += 1
    print(f'repair_location: {repaired:,} locations corrected')

    first = min((p['first_seen'] for p in recs.values()), default='')
    out = dict(metadata=dict(kind='cumulative', generated_at=releases[-1] if releases else '', releases=releases,
                             n=len(recs), first_collected=first, onet_mapper=MAPPER, skills_extractor=SKILLS,
                             requirements=REQUIREMENTS_VERSION,
                             dedupe='hash_id (title|company|location); first-seen version kept'),
               postings=sorted(recs.values(), key=lambda p: p['first_seen']))
    with open(a.out, 'w') as fh: json.dump(out, fh, separators=(',', ':'))
    print(f'{len(releases)} releases -> {len(recs):,} unique postings -> {a.out} ({os.path.getsize(a.out) / 1e6:.1f} MB)')


if __name__ == '__main__':
    sys.exit(main())
