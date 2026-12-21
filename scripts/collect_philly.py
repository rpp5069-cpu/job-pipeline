"""Daily Jooble collection for Greater Philadelphia, four domains (CS, MBA, DATA_ANALYTICS, AI).

Replaces the all-occupations collection (Dec 9–30, 2026). Now uses only the four pipeline
keywords and runs domain_of() on every incoming title, so physicians, attorneys and drivers
never reach the data file.

Each run spends at most PHL_BUDGET requests (Jooble allows about 100 a day and the weekly
run uses Monday's). Searches are worked through breadth first (page 1 of every keyword and
town, then page 2 ...), carrying on each day from where the last run stopped, so every
search is covered before any is repeated.

Output: data/philly_all.json, cumulative over the window:
  {"metadata": {...}, "postings": [{hash_id, title, company, location, salary, job_url,
    posted_date, source, search_keyword, search_location, first_seen, last_seen, days_seen,
    domain, required_skills, onet_skills, skills_from}, ...]}
Skills come from the title and Jooble's snippet, with the same rules as the weekly collection:
required_skills = technical skills (scripts/skills_v2.py), onet_skills = O*NET skills
(analysis/onet_map_v4.py). skills_from = 'snippet' marks a posting whose skills were checked;
postings saved before skills were recorded get them the next time a search returns them.
degrees / exp_years = the degree and years of experience the snippet states (scripts/requirements_text.py),
left out when it states none; reqs_from = 'snippet' marks a posting whose snippet was checked for them.
The snippet itself is not stored.
The dashboard's Greater Philadelphia section reads it; postings outside the five counties
(Jooble's location search is fuzzy) are kept here and left out there.

Usage (GitHub Actions; JOOBLE_KEY in the environment):
  python scripts/collect_philly.py data/philly_all.json
  python scripts/collect_philly.py --clean-only data/philly_all.json
"""
import argparse
import datetime as dt
import hashlib
import html
import json
import os
import sys
import re
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from domain_filter import domain_of, DOMAIN_FILTER_VERSION  # noqa: E402
import skills_v2  # noqa: E402
from requirements_text import add_requirements, REQUIREMENTS_VERSION  # noqa: E402

_onet = {}
exec(open(os.path.join(HERE, '..', 'analysis', 'onet_map_v4.py'), encoding='utf-8').read(), _onet)
onet_match, ONET_MAPPER_VERSION = _onet['onet_match'], _onet['ONET_MAPPER_VERSION']

START = os.environ.get('PHL_START', '2026-12-09')
END = os.environ.get('PHL_END', '2026-12-30')          # last day that collects
BUDGET = int(os.environ.get('PHL_BUDGET', '90'))      # requests per run
MAX_PAGES = int(os.environ.get('PHL_MAX_PAGES', '3'))
PER_PAGE = int(os.environ.get('PHL_PER_PAGE', '50'))  # Jooble's ResultOnPage
DELAY = 0.8

# One anchor town per county; Jooble's location search includes nearby places.
LOCATIONS = ['Philadelphia, PA', 'King of Prussia, PA', 'West Chester, PA', 'Media, PA', 'Doylestown, PA']

# Four-domain Jooble queries from the notebook (no empty search, no other occupations).
JOOBLE_QUERIES = {
    'CS': [
        'software engineer', 'DevOps engineer', 'cloud engineer',
        'backend developer', 'full stack developer', 'cybersecurity analyst',
        'systems architect', 'platform engineer', 'solutions architect',
        'security engineer', 'network engineer',
    ],
    'MBA': [
        'strategy consultant', 'product manager', 'business analyst',
        'operations manager', 'management consultant', 'financial analyst',
        'corporate strategy', 'program manager', 'management analyst',
    ],
    'DATA_ANALYTICS': [
        'data analyst', 'business intelligence analyst', 'analytics engineer',
        'data engineer', 'BI developer', 'quantitative analyst',
        'data visualization analyst', 'reporting analyst', 'statistician',
    ],
    'AI': [
        'machine learning engineer', 'AI researcher', 'NLP engineer',
        'MLOps engineer', 'generative AI engineer', 'applied scientist',
        'deep learning engineer', 'LLM engineer', 'computer vision engineer',
        'reinforcement learning engineer', 'AI product manager',
        'prompt engineer', 'data scientist',
    ],
}

# Flat keyword list (insertion order across domains, deduped).
KEYWORDS = list(dict.fromkeys(kw for kws in JOOBLE_QUERIES.values() for kw in kws))

US_STATES = {'Pennsylvania': 'PA', 'New Jersey': 'NJ', 'Delaware': 'DE', 'Maryland': 'MD', 'New York': 'NY'}


def norm_location(raw):
    raw = (raw or '').strip()
    if not raw:
        return 'Unknown, US'
    for full, ab in US_STATES.items():
        raw = raw.replace(full, ab)
    return raw if raw.endswith(', US') else raw + ', US'


def clean_snippet(raw):
    """Jooble snippets carry HTML tags and entities; return plain text."""
    text = html.unescape(re.sub(r'<[^>]+>', ' ', raw or ''))
    return re.sub(r'\s+', ' ', text).strip()


def add_skills(p, title, snippet):
    """Set required_skills / onet_skills on posting p from its title and Jooble snippet."""
    tech = skills_v2.extract_skills(title, snippet)
    p['required_skills'] = tech
    p['onet_skills'] = sorted(onet_match(f'{title} {snippet} {" ".join(tech)}'))
    p['skills_from'] = 'snippet'


def add_reqs(p, title, snippet):
    """Record the degree and years of experience the snippet states, once per posting."""
    add_requirements(p, f'{title} {snippet}')
    p['reqs_from'] = 'snippet'


def make_hash(title, company, location):
    return hashlib.sha1(f'{title}|{company}|{location}'.lower().encode()).hexdigest()[:16]


def plan():
    """Every search, breadth first: page 1 of all keyword x town pairs, then page 2, ..."""
    return [(p, k, loc) for p in range(1, MAX_PAGES + 1) for k in KEYWORDS for loc in LOCATIONS]


def _filter_and_tag(by_id):
    """Apply domain_of() to by_id in-place: remove outside titles, tag kept ones with domain."""
    to_remove = []
    for h, p in by_id.items():
        d = domain_of(p.get('title', ''))
        if d is None:
            to_remove.append(h)
        elif not p.get('domain'):
            p['domain'] = d
    for h in to_remove:
        del by_id[h]
    return len(to_remove)


def clean_only(out_path):
    """Filter existing file in-place; make no network requests."""
    try:
        store = json.load(open(out_path, encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f'Cannot open {out_path}: {e}')
        return 1
    by_id = {p['hash_id']: p for p in store['postings']}
    before = len(by_id)
    removed = _filter_and_tag(by_id)
    kept = len(by_id)
    meta = store['metadata']
    # Reset cursor and empty_searches when the keyword list changed.
    if meta.get('keywords') != KEYWORDS:
        meta['cursor'] = 0
        meta['empty_searches'] = []
    meta.update({
        'filter_version': DOMAIN_FILTER_VERSION,
        'clean_only_run': dt.datetime.now(dt.timezone.utc).date().isoformat(),
        'purpose': 'Greater Philadelphia highest-paying jobs (CS, MBA, DATA_ANALYTICS, AI)',
        'keywords': KEYWORDS,
        'searches_per_sweep': len(plan()),
        'n': kept,
    })
    store['metadata'] = meta
    store['postings'] = sorted(by_id.values(), key=lambda p: (p['first_seen'], p['hash_id']))
    with open(out_path, 'w', encoding='utf-8') as fh:
        json.dump(store, fh, separators=(',', ':'))
    print(f'clean-only: {before} in -> {kept} kept, {removed} removed (filter {DOMAIN_FILTER_VERSION})')
    return 0


def main(out_path, clean=False):
    if clean:
        return clean_only(out_path)

    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    if not (START <= today <= END):
        print(f'Outside the collection window {START} to {END}; nothing to do.')
        return 0
    key = os.environ.get('JOOBLE_KEY')
    if not key:
        print('JOOBLE_KEY missing.')
        return 1

    import requests

    try:
        store = json.load(open(out_path, encoding='utf-8'))
    except (FileNotFoundError, json.JSONDecodeError):
        store = {'metadata': {}, 'postings': []}
    meta = store['metadata']

    # Apply domain filter to records loaded from the existing file; tag kept ones.
    by_id = {p['hash_id']: p for p in store['postings']}
    _filter_and_tag(by_id)

    # Reset cursor and empty_searches if the keyword list changed.
    if meta.get('keywords') != KEYWORDS:
        meta['cursor'] = 0
        meta['empty_searches'] = []

    searches = plan()
    cursor = meta.get('cursor', 0) % len(searches)
    empty = set(tuple(x) for x in meta.get('empty_searches', []))

    url = f'https://jooble.org/api/{key}'
    used = new = seen = skipped_domain = skills_added = reqs_added = 0
    stats = {'http_429': 0, 'http_other': 0, 'errors': 0}
    stopped = ''
    i = cursor
    skipped = 0
    while used < BUDGET and skipped < len(searches):
        page, kw, loc = searches[i]
        i = (i + 1) % len(searches)
        # skip a later page whose earlier page came back empty
        if page > 1 and (page - 1, kw, loc) in empty:
            skipped += 1
            continue
        skipped = 0
        payload = {'keywords': kw, 'location': loc, 'page': page, 'ResultOnPage': PER_PAGE}
        used += 1
        try:
            r = requests.post(url, json=payload, timeout=30)
        except requests.RequestException as e:
            stats['errors'] += 1
            print(f'network error {kw!r} @ {loc} p{page}: {e}')
            continue
        if r.status_code == 429:
            stats['http_429'] += 1
            stopped = f'HTTP 429 at {kw!r} @ {loc} p{page} (Retry-After {r.headers.get("Retry-After", "none")})'
            i = (i - 1) % len(searches)   # retry this one next run
            break
        if r.status_code >= 400:
            stats['http_other'] += 1
            print(f'HTTP {r.status_code} {kw!r} @ {loc} p{page}: {r.text[:200]}')
            continue
        jobs = r.json().get('jobs', []) or []
        if not jobs:
            empty.add((page, kw, loc))
        else:
            empty.discard((page, kw, loc))
        for j in jobs:
            title = (j.get('title') or '').strip()
            company = (j.get('company') or '').strip() or 'Unknown Company'
            location = norm_location(j.get('location'))
            snippet = clean_snippet(j.get('snippet'))
            d = domain_of(title)
            if d is None:
                skipped_domain += 1
                continue
            seen += 1
            h = make_hash(title, company, location)
            p = by_id.get(h)
            if p is None:
                p = by_id[h] = {'hash_id': h, 'title': title, 'company': company, 'location': location,
                                 'salary': (j.get('salary') or '').strip(), 'job_url': j.get('link', ''),
                                 'posted_date': str(j.get('updated', ''))[:10], 'source': 'Jooble',
                                 'search_keyword': kw, 'search_location': loc,
                                 'first_seen': today, 'last_seen': today, 'days_seen': 1,
                                 'domain': d}
                add_skills(p, title, snippet)
                add_reqs(p, title, snippet)
                new += 1
            else:
                if p['last_seen'] != today:
                    p['days_seen'] = p.get('days_seen', 1) + 1
                p['last_seen'] = today
                if not p.get('salary') and j.get('salary'):
                    p['salary'] = j['salary'].strip()
                if not p.get('domain'):
                    p['domain'] = d
                if p.get('skills_from') != 'snippet':
                    add_skills(p, title, snippet)
                    skills_added += 1
                if p.get('reqs_from') != 'snippet':
                    add_reqs(p, title, snippet)
                    reqs_added += 1
        time.sleep(DELAY)

    runs = meta.get('runs', []) + [{'date': today, 'requests': used, 'jobs_returned': seen, 'new_postings': new,
                                     'cursor_from': cursor, 'cursor_to': i, 'stopped': stopped,
                                     'skipped_domain': skipped_domain, 'skills_added_to_older': skills_added,
                                     'reqs_added_to_older': reqs_added, **stats}]
    store = {'metadata': {'kind': 'philly_collection',
                           'purpose': 'Greater Philadelphia highest-paying jobs (CS, MBA, DATA_ANALYTICS, AI)',
                           'filter_version': DOMAIN_FILTER_VERSION,
                           'skills_extractor': skills_v2.SKILLS_EXTRACTOR_VERSION, 'onet_mapper': ONET_MAPPER_VERSION,
                           'requirements': REQUIREMENTS_VERSION,
                           'window': [START, END], 'locations': LOCATIONS, 'keywords': KEYWORDS,
                           'max_pages': MAX_PAGES, 'per_page': PER_PAGE,
                           'searches_per_sweep': len(searches), 'cursor': i,
                           'empty_searches': sorted(list(x) for x in empty), 'runs': runs,
                           'updated': today, 'n': len(by_id)},
             'postings': sorted(by_id.values(), key=lambda p: (p['first_seen'], p['hash_id']))}
    os.makedirs(os.path.dirname(out_path) or '.', exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as fh:
        json.dump(store, fh, separators=(',', ':'))
    print(f'{today}: {used} requests, {seen} domain-matched, {new} new, {skipped_domain} skipped (outside domain); '
          f'{len(by_id)} total. Cursor {cursor} -> {i} of {len(searches)}. {stopped}')
    print('::notice::Philadelphia collection', json.dumps(runs[-1]))
    return 0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('out', nargs='?', default='data/philly_all.json',
                    help='Path to philly_all.json')
    ap.add_argument('--clean-only', action='store_true',
                    help='Filter the existing file and exit without making Jooble requests')
    args = ap.parse_args()
    sys.exit(main(args.out, clean=args.clean_only))
