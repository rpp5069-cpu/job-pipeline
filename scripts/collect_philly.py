"""Daily Jooble collection for Greater Philadelphia, all occupations.

For Dr. Luna Yang's request (Dec 8, 2026): the top 10 highest-paying jobs in Philadelphia and the
surrounding Pennsylvania counties (Delaware, Montgomery, Chester, Bucks), from a two- to
three-week sample of postings. The weekly collection searches only CS, MBA, AI and data
analytics jobs nationwide, so this collects separately: broad occupation keywords, searched
at one anchor town in each county, every day of the window.

Each run spends at most PHL_BUDGET requests (Jooble allows about 100 a day and the weekly
run uses Monday's). Searches are worked through breadth first (page 1 of every keyword and
town, then page 2 ...), carrying on each day from where the last run stopped, so every
search is covered before any is repeated.

Output: data/philly_all.json, cumulative over the window:
  {"metadata": {...}, "postings": [{hash_id, title, company, location, salary, job_url,
    posted_date, source, search_keyword, search_location, first_seen, last_seen, days_seen}, ...]}
The dashboard's Greater Philadelphia section reads it; postings outside the five counties
(Jooble's location search is fuzzy) are kept here and left out there.

Usage (GitHub Actions; JOOBLE_KEY in the environment):
  python scripts/collect_philly.py data/philly_all.json
"""
import datetime as dt
import hashlib
import json
import os
import sys
import time

import requests

START = os.environ.get('PHL_START', '2026-12-09')
END = os.environ.get('PHL_END', '2026-12-30')          # last day that collects
BUDGET = int(os.environ.get('PHL_BUDGET', '90'))      # requests per run
MAX_PAGES = int(os.environ.get('PHL_MAX_PAGES', '3'))
PER_PAGE = int(os.environ.get('PHL_PER_PAGE', '50'))  # Jooble's ResultOnPage
DELAY = 0.8

# One anchor town per county; Jooble's location search includes nearby places.
LOCATIONS = ['Philadelphia, PA', 'King of Prussia, PA', 'West Chester, PA', 'Media, PA', 'Doylestown, PA']

# Broad occupation families (SOC major groups), weighted to where high pay is posted.
# '' asks Jooble for every job at the location.
KEYWORDS = [
    '', 'physician', 'surgeon', 'anesthesiologist', 'psychiatrist', 'dentist', 'pharmacist',
    'nurse practitioner', 'physician assistant', 'registered nurse', 'physical therapist',
    'attorney', 'lawyer', 'chief', 'vice president', 'director', 'senior manager', 'manager',
    'engineer', 'software engineer', 'data scientist', 'architect', 'scientist', 'research',
    'finance', 'financial analyst', 'accountant', 'actuary', 'investment', 'portfolio manager',
    'sales', 'account executive', 'marketing', 'consultant', 'product manager', 'project manager',
    'human resources', 'operations', 'supply chain', 'professor', 'teacher', 'administrator',
    'technician', 'electrician', 'construction', 'maintenance', 'driver', 'warehouse',
    'customer service', 'administrative assistant', 'cook', 'security',
]

US_STATES = {'Pennsylvania': 'PA', 'New Jersey': 'NJ', 'Delaware': 'DE', 'Maryland': 'MD', 'New York': 'NY'}


def norm_location(raw):
    raw = (raw or '').strip()
    if not raw:
        return 'Unknown, US'
    for full, ab in US_STATES.items():
        raw = raw.replace(full, ab)
    return raw if raw.endswith(', US') else raw + ', US'


def make_hash(title, company, location):
    return hashlib.sha1(f'{title}|{company}|{location}'.lower().encode()).hexdigest()[:16]


def plan():
    """Every search, breadth first: page 1 of all keyword x town pairs, then page 2, ..."""
    return [(p, k, loc) for p in range(1, MAX_PAGES + 1) for k in KEYWORDS for loc in LOCATIONS]



def clean_only(out_path):
    """Reload KEYWORDS and update searches_per_sweep; reset cursor if keywords changed."""
    try:
        store = json.load(open(out_path))
    except (FileNotFoundError, json.JSONDecodeError):
        store = {"metadata": {}, "postings": []}
    meta = store.get("metadata", {})
    old_keywords = meta.get("keywords", [])
    new_searches = plan()
    keywords_changed = old_keywords != KEYWORDS
    if keywords_changed:
        meta["cursor"] = 0
        meta["empty_searches"] = []
    meta["keywords"] = KEYWORDS
    meta["searches_per_sweep"] = len(new_searches)
    store["metadata"] = meta
    json.dump(store, open(out_path, "w"), separators=(",", ":"))
    action = "reset cursor and empty_searches (keywords changed)" if keywords_changed else "updated searches_per_sweep (keywords unchanged)"
    print(f"clean-only: {action}")
    return 0


def main(out_path):
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    if not (START <= today <= END):
        print(f'Outside the collection window {START} to {END}; nothing to do.')
        return 0
    key = os.environ.get('JOOBLE_KEY')
    if not key:
        print('JOOBLE_KEY missing.')
        return 1
    try:
        store = json.load(open(out_path))
    except (FileNotFoundError, json.JSONDecodeError):
        store = {'metadata': {}, 'postings': []}
    meta = store['metadata']
    by_id = {p['hash_id']: p for p in store['postings']}
    searches = plan()
    cursor = meta.get('cursor', 0) % len(searches)
    empty = set(tuple(x) for x in meta.get('empty_searches', []))   # (page, kw, loc) that returned nothing

    url = f'https://jooble.org/api/{key}'
    used = new = seen = 0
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
            h = make_hash(title, company, location)
            seen += 1
            p = by_id.get(h)
            if p is None:
                p = by_id[h] = {'hash_id': h, 'title': title, 'company': company, 'location': location,
                                'salary': (j.get('salary') or '').strip(), 'job_url': j.get('link', ''),
                                'posted_date': str(j.get('updated', ''))[:10], 'source': 'Jooble',
                                'search_keyword': kw, 'search_location': loc,
                                'first_seen': today, 'last_seen': today, 'days_seen': 1}
                new += 1
            else:
                if p['last_seen'] != today:
                    p['days_seen'] = p.get('days_seen', 1) + 1
                p['last_seen'] = today
                if not p.get('salary') and j.get('salary'):
                    p['salary'] = j['salary'].strip()
        time.sleep(DELAY)

    runs = meta.get('runs', []) + [{'date': today, 'requests': used, 'jobs_returned': seen, 'new_postings': new,
                                    'cursor_from': cursor, 'cursor_to': i, 'stopped': stopped, **stats}]
    store = {'metadata': {'kind': 'philly_collection', 'purpose': 'Greater Philadelphia highest-paying jobs (all occupations)',
                          'window': [START, END], 'locations': LOCATIONS, 'keywords': KEYWORDS, 'max_pages': MAX_PAGES,
                          'per_page': PER_PAGE, 'searches_per_sweep': len(searches), 'cursor': i,
                          'empty_searches': sorted(list(x) for x in empty), 'runs': runs, 'updated': today,
                          'n': len(by_id)},
             'postings': sorted(by_id.values(), key=lambda p: (p['first_seen'], p['hash_id']))}
    os.makedirs(os.path.dirname(out_path) or '.', exist_ok=True)
    json.dump(store, open(out_path, 'w'), separators=(',', ':'))
    print(f'{today}: {used} requests, {seen} jobs returned, {new} new; {len(by_id)} postings in total. '
          f'Cursor {cursor} -> {i} of {len(searches)}. {stopped}')
    print('::notice::Philadelphia collection', json.dumps(runs[-1]))
    return 0


if __name__ == "__main__":
    path = sys.argv[-1] if len(sys.argv) > 1 and not sys.argv[-1].startswith("-") else "data/philly_all.json"
    if "--clean-only" in sys.argv:
        sys.exit(clean_only(path))
    else:
        sys.exit(main(path))

