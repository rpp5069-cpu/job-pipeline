"""Build v14_wage_inputs.csv.gz: v13_wage_inputs plus the controls Dr. Yang listed on Dec 14 that need the posting text.

Run once (or from the Colab notebook build_v14_controls_colab.ipynb), in the folder that holds corpus_v10b.json.gz, v12_matrices.json, onet_map_v4.py
and core_v10_parts.py:   python build_v14_controls.py
Rows and the v13 columns are identical to v13_wage_inputs.csv.gz (checked at the end). Added columns:
  education      highest degree named in title + snippet: phd, masters, bachelors, associate_or_hs, none_stated
  experience     years of experience named in the text: 0-2, 3-5, 6-9, 10+, none_stated
  remote         1 if the location or the text says remote (hybrid counts as 0)
  emp_type       full_time, part_time, contract, temporary, internship, none_stated (text keywords)
  metro          "City, ST" from the location, pooled to "Other" below 30 postings per source; "Remote" if remote
Jooble snippets are about 280 characters, so most postings will be none_stated for education and experience.
"""

import json, gzip, re, sys, os, numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
D = json.load(open(os.path.join(HERE, 'v12_matrices.json')))
C = pd.DataFrame(json.loads(gzip.decompress(open(os.path.join(HERE, 'corpus_v10b.json.gz'), 'rb').read()))['postings'])
ns = {}; exec(open(os.path.join(HERE, 'onet_map_v4.py')).read(), ns); SK = sorted(ns['ONET_SKILLS_MAP'])
import core_v10_parts as core; core.SKILLS = SK

lst = lambda x: x if isinstance(x, list) else (eval(x) if x else [])
C['sk'] = C.onet_clean.map(lst)
C = C[C.sk.str.len() > 0].copy(); C['family'] = C.title.map(core.family)
keep = {s: set(D['matrices'][s]['30']['families']) for s in ['USAJobs', 'Jooble']}
C = C[[f in keep[s] for s, f in zip(C.source, C.family)]].reset_index(drop=True)

C['salary_usd'] = C.salary.map(core.annual_salary); C['disclosed'] = C.salary_usd.notna().astype(int)
C['month'] = C.first_seen.str[:7]
def state(loc):
    loc = str(loc or '')
    if loc.lower().startswith('remote'): return 'REMOTE'
    p = [x.strip() for x in loc.split(',')]
    return p[-2] if len(p) >= 2 and re.fullmatch(r'[A-Z]{2}', p[-2]) else 'OTHER'
C['state'] = C.location.map(state)
SEN = [('executive', r'\b(chief|vice president|vp|director|head of)\b'), ('manager', r'\b(manager|supervisor|supervisory)\b'),
       ('senior', r'\b(senior|sr\.?|lead|principal|staff)\b'),
       ('junior', r'\b(junior|jr\.?|entry|intern|internship|associate|trainee|early talent|assistant)\b')]
def seniority(t):
    t = (t or '').lower()
    return next((k for k, rx in SEN if re.search(rx, t)), 'mid')
C['seniority'] = C.title.map(seniority)
usa = C.source == 'USAJobs'
C['payplan'] = C.grade.replace('', np.nan).where(usa)
C['payplan_group'] = pd.Series(np.where(C.payplan.isin(['GS', 'GG']), 'GS/GG', 'Other plans'), index=C.index).where(usa)
def pooled(s, m=30):
    vc = s.value_counts(); return s.where(s.map(vc) >= m, 'Other')
C['employer'] = C.groupby('source').company.transform(lambda s: pooled(s.fillna('Other')))
C['n_tech'] = C.required_skills.map(lambda x: len(lst(x)))
sal = C.salary.fillna('').astype(str)
C['sal_hourly'] = sal.str.contains(r'per hour|PH\b|/hr|hour', case=False).astype(int)
C['sal_range'] = sal.str.count(r'\$').ge(2).astype(int)
for k in SK: C['sk_' + k] = C.sk.map(lambda s: int(k in s))

cols = ['source', 'family', 'salary_usd', 'disclosed', 'domain', 'state', 'seniority', 'month', 'payplan', 'payplan_group',
        'employer', 'n_tech', 'sal_hourly', 'sal_range'] + ['sk_' + k for k in SK]
TXT = (C.title.fillna('') + ' ' + C.description.fillna('')).str.lower()
def education(t):
    if re.search(r'\b(ph\.?d\.?|doctorate|doctoral)(?!\w)', t): return 'phd'
    if re.search(r"\b(master'?s|m\.s\.|msc|mba|m\.a\.)(?!\w)|graduate degree", t): return 'masters'
    if re.search(r"\b(bachelor'?s|b\.s\.|b\.a\.|bsc|undergraduate degree|4-year degree|four-year degree)(?!\w)", t): return 'bachelors'
    if re.search(r"\b(associate'?s degree|associate degree|high school|ged)\b", t): return 'associate_or_hs'
    return 'none_stated'
def experience(t):
    m = re.findall(r'(\d{1,2})\s*\+?\s*(?:-|to)?\s*(?:\d{1,2})?\s*\+?\s*(?:years?|yrs?)', t)
    if not m: return 'none_stated'
    y = min(int(x) for x in m)
    return '0-2' if y <= 2 else '3-5' if y <= 5 else '6-9' if y <= 9 else '10+'
def emp_type(t):
    for k, rx in [('internship', r'\bintern(ship)?\b'), ('part_time', r'\bpart[- ]time\b'), ('temporary', r'\b(temporary|temp)\b'),
                  ('contract', r'\b(contract|contractor|c2c|1099)\b'), ('full_time', r'\bfull[- ]time\b')]:
        if re.search(rx, t): return k
    return 'none_stated'
C['education'] = TXT.map(education)
C['experience'] = TXT.map(experience)
C['remote'] = ((C.state == 'REMOTE') | TXT.str.contains(r'\bremote\b') & ~TXT.str.contains(r'\bhybrid\b')).astype(int)
C['emp_type'] = TXT.map(emp_type)
def city(loc):
    loc = str(loc or ''); p = [x.strip() for x in loc.split(',')]
    if loc.lower().startswith('remote'): return 'Remote'
    return f'{p[0]}, {p[-2]}' if len(p) >= 2 and re.fullmatch(r'[A-Z]{2}', p[-2]) else 'Other'
C['metro'] = C.groupby('source').location.transform(lambda s: pooled(s.map(city)))
NEW = ['education', 'experience', 'remote', 'emp_type', 'metro']
out = C[cols + NEW]; out.to_csv(os.path.join(HERE, 'v14_wage_inputs.csv.gz'), index=False, compression='gzip')
v13p = os.path.join(HERE, 'v13_wage_inputs.csv.gz')
if os.path.exists(v13p):
    V = pd.read_csv(v13p, low_memory=False)
    assert len(V) == len(out) and (V.family.values == out.family.values).all(), 'rows differ from v13_wage_inputs.csv.gz'
    print('rows match v13_wage_inputs.csv.gz')
for k in NEW[:-1]: print(out[out.source == 'Jooble'][k].value_counts().to_dict())
print('metro categories (Jooble):', out[out.source == 'Jooble'].metro.nunique())

v12 = os.path.join(HERE, 'v12_wage_inputs.csv.gz')
if os.path.exists(v12):
    W = pd.read_csv(v12, low_memory=False)
    key = ['source', 'family', 'domain', 'month', 'state', 'payplan', 'disclosed', 'salary_usd', 'seniority'] + ['sk_' + k for k in SK]
    a, b = W[key].copy(), out[key].copy()
    for d in (a, b): d['payplan'] = d.payplan.astype(str); d['salary_usd'] = d.salary_usd.round(2).fillna(-1)
    same = a.groupby(key, dropna=False).size().sort_index().equals(b.groupby(key, dropna=False).size().sort_index())
    assert same, 'v12 columns do not match v12_wage_inputs.csv.gz'
    print('v12 columns match v12_wage_inputs.csv.gz')
print(out.shape, 'rows written to v14_wage_inputs.csv.gz')
