"""Monthly windows for the CoDIT longitudinal profile (plan amendment 2).

  python build_windows.py <releases_dir> <out.json.gz>

Rules (logged in codit2027_analysis_plan.json, amendment 2):
- Releases: the scheduled Monday runs only, 2026-07-06 to 2026-11-30. The 2026-06-24..27 launch/test runs,
  the single June Monday release (2026-06-29) and the three 2026-11-05 re-runs are excluded from the windows.
- Window = calendar month of the release date. A posting is in a month's window if it appears in ANY of that
  month's releases, counted once per window (hash_id). A posting live across a month boundary appears in both
  months; windows are overlapping snapshots of the live market, not disjoint cohorts.
- Source completeness: a release counts for a source only if that source's collection was complete. Jooble hit
  its API request quota on 2026-11-16, -23 and -30 (20 of 42 keywords collected), so Jooble uses the 19 releases
  2026-07-06..11-09 and the November Jooble window covers Nov 2 and Nov 9 only. USAJobs uses all 22 releases.
- Sampling frame: per source, only postings retrieved by a search_keyword that source collected in every one of
  its complete releases (Jooble 42 of 42, USAJobs all stable keywords), so all four domains stay in both strata.
- era == 'current' only (the pipeline's 'historical' records predate its 2026-01-01 epoch).
- Labels: onet_clean (mapper v4) on title + description + extracted skills, i.e. amendment 1's primary rule;
  the pipeline's stored labels are kept as onet_stored for sensitivity. The 35-skill vocabulary is fixed.
- Each posting's text is taken from the first release in which it appears (first-seen version, as build_corpus.py).
"""
import json, glob, gzip, hashlib, os, sys, ast, collections

REL_DIR, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
ns = {}; exec(open(os.path.join(HERE, 'onet_map_v4.py')).read(), ns)
onet_match, MAPPER = ns['onet_match'], ns['ONET_MAPPER_VERSION']

def as_list(v):
    if isinstance(v, str):
        try: v = ast.literal_eval(v)
        except Exception: return []
    return [x for x in (v or []) if str(x).strip()]

def is_window_release(tag):            # tag = YYYYMMDD_HHMM
    d = tag[:8]
    return '20260706' <= d <= '20261130' and not d.startswith('20261105')

files = [f for f in sorted(glob.glob(os.path.join(REL_DIR, 'MASTER_*.json'))) if is_window_release(os.path.basename(f)[7:20])]
releases, keyed = [], {}
for f in files:
    raw = open(f, 'rb').read(); tag = os.path.basename(f)[7:20]
    P = [p for p in json.loads(raw)['postings'] if p.get('era') == 'current']
    releases.append(dict(file=os.path.basename(f), tag=tag, month=f'{tag[:4]}-{tag[4:6]}', sha256=hashlib.sha256(raw).hexdigest(),
                         postings_current=len(P)))
    keyed[tag] = P

JOOBLE_QUOTA_FAIL = {'20261116', '20261123', '20261130'}          # metadata/collection counts: 20 of 42 keywords
def complete(src, tag):
    return not (src == 'Jooble' and tag[:8] in JOOBLE_QUOTA_FAIL)
frame = set()
for src in ('Jooble', 'USAJobs'):
    tags = [t for t in keyed if complete(src, t)]
    frame |= set.intersection(*[{(p['source'], p['search_keyword']) for p in keyed[t] if p['source'] == src} for t in tags])
allpairs = set.union(*[{(p['source'], p['search_keyword']) for p in P} for P in keyed.values()])
for r in releases:
    r['complete_sources'] = [s for s in ('Jooble', 'USAJobs') if complete(s, r['tag'])]

recs, windows = {}, collections.defaultdict(set)
for r in releases:
    for p in keyed[r['tag']]:
        if (p['source'], p['search_keyword']) not in frame or not complete(p['source'], r['tag']): continue
        h = p['hash_id']; windows[r['month']].add(h)
        if h in recs: continue
        skills = as_list(p.get('required_skills'))
        desc = p.get('description') or ''
        if p['source'] == 'USAJobs': desc = desc[:600]        # amendment 3: one measurement across all months
        recs[h] = dict(hash_id=h, source=p['source'], domain=p['domain'], title=p.get('title', ''), company=p.get('company', ''),
                       description=desc, description_full_len=len(p.get('description') or ''), salary=p.get('salary', ''), posted_date=p.get('posted_date', ''),
                       search_keyword=p['search_keyword'], first_seen=r['tag'],
                       onet_stored=sorted(set(as_list(p.get('onet_skills')))),
                       onet_clean=sorted(onet_match(f"{p.get('title') or ''} {desc} {' '.join(skills)}")))
for r in releases:
    r['in_frame'] = sum(1 for p in keyed[r['tag']] if (p['source'], p['search_keyword']) in frame and complete(p['source'], r['tag']))

out = dict(metadata=dict(rules=__doc__, mapper=MAPPER, releases=releases,
                         frame=sorted(map(list, frame)), frame_size=len(frame), pairs_seen=len(allpairs),
                         windows={m: sorted(hs) for m, hs in sorted(windows.items())}),
           postings=list(recs.values()))
with gzip.open(OUT, 'wt') as fh: json.dump(out, fh)
print(f'{len(files)} releases | frame {len(frame)}/{len(allpairs)} (source, keyword) pairs | {len(recs):,} unique postings')
for m, hs in sorted(windows.items()):
    n = len(hs); by = collections.Counter(recs[h]['source'] for h in hs)
    print(f'  {m}: {sum(1 for r in releases if r["month"] == m)} releases, {n:,} postings  {dict(by)}')
