"""Corpus for CoDIT 2027 v10b (plan amendment 3): the v10 corpus with technical-skill labels repaired.

Identical to build_corpus_v10.py except that the pipeline's substring-matched technical skills
(required_skills), which are appended to the text before O*NET mapping, are first repaired with
scripts/skills_v2.py. Substring matches such as "Scala" in "scalable" had added false Programming labels.

Original v10 docstring:

    python build_corpus_v10.py <releases_dir> <out.json.gz>

- The 22 scheduled Monday releases from 2026-07-06 to 2026-11-30 (the three manual Nov 5 runs and
  the June test runs are not weekly releases and are excluded; the Dec 1 rerun is after the window).
- Jooble records from the Nov 16, Nov 23 and Nov 30 releases are excluded (API quota shortfall:
  partial keyword coverage). USAJobs records from those releases are kept.
- One record per hash_id (title|company|location); first-seen version kept; first_seen = release date.
- USAJobs descriptions are harmonised to their first 600 characters (all releases before Nov 30 stored
  600 characters) before mapping. Jooble descriptions are ~280-character API snippets as stored.
- onet_clean = mapper v4 on title + harmonised description + extracted skills; onet_stored kept.
"""
import json, glob, gzip, hashlib, os, re, sys, collections
REL_DIR, OUT = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'scripts')); sys.path.insert(0, HERE); import skills_v2
ns = {}; exec(open(os.path.join(HERE, 'onet_map_v4.py')).read(), ns); onet_match, MAPPER = ns['onet_match'], ns['ONET_MAPPER_VERSION']
USA_CHARS = 600
JOOBLE_EXCLUDED = {'20261116', '20261123', '20261130'}
def day(f): return os.path.basename(f)[7:15]
files = sorted(f for f in glob.glob(os.path.join(REL_DIR, 'MASTER_*.json'))
               if '20260706' <= day(f) <= '20261130' and day(f) != '20261105')
assert len(files) == 22, len(files)
manifest, recs, seen = [], {}, collections.defaultdict(list)
for f in files:
    raw = open(f, 'rb').read(); d = day(f); P = json.loads(raw)['postings']
    manifest.append(dict(file=os.path.basename(f), sha256=hashlib.sha256(raw).hexdigest(), postings=len(P),
                         jooble_excluded=d in JOOBLE_EXCLUDED))
    for p in P:
        if p['source'] == 'Jooble' and d in JOOBLE_EXCLUDED: continue
        h = p['hash_id']; seen[h].append(d)
        if h in recs: continue
        desc = p.get('description', '') or ''
        if p['source'] == 'USAJobs': desc = desc[:USA_CHARS]
        recs[h] = dict(hash_id=h, source=p['source'], domain=p['domain'], title=p.get('title', ''), company=p.get('company', ''),
                       location=p.get('location', ''), description=desc, required_skills=skills_v2.repair_stored(p.get('required_skills') or [], p.get('title', ''), p.get('description', '') or ''),
                       required_skills_stored=p.get('required_skills') or [],
                       salary=p.get('salary', ''), grade=p.get('grade', ''), posted_date=p.get('posted_date', ''),
                       onet_stored=sorted(set(p.get('onet_skills') or [])), first_seen=f'{d[:4]}-{d[4:6]}-{d[6:]}')
for h, r in recs.items():
    r['onet_clean'] = sorted(onet_match(f"{r['title'] or ''} {r['description']} {' '.join(r['required_skills'])}"))
    r['weeks_seen'] = len(seen[h])
P = list(recs.values())
out = dict(metadata=dict(releases=manifest, n=len(P), usajobs_chars=USA_CHARS, jooble_excluded_releases=sorted(JOOBLE_EXCLUDED),
                         dedupe='hash_id (title|company|location); first-seen version kept', onet_mapper=MAPPER, skills_extractor=skills_v2.SKILLS_EXTRACTOR_VERSION), postings=P)
with gzip.GzipFile(OUT, 'wb', mtime=0) as fh: fh.write(json.dumps(out, sort_keys=True).encode())
c = collections.Counter(p['source'] for p in P); dm = collections.Counter(p['domain'] for p in P)
mapped = {s: sum(1 for p in P if p['source'] == s and p['onet_clean']) for s in c}
print(len(P), dict(c), dict(dm), 'mapped', mapped, 'sha256', hashlib.sha256(open(OUT, 'rb').read()).hexdigest())
