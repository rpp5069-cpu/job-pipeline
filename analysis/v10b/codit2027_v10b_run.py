"""CoDIT 2027 v10b (plan amendment 3: repaired technical-skill labels). Otherwise identical to v10: every number in Section IV, plus the pre-specified tests T1-T5 (plan amendment 2).

    python codit2027_v10_run.py corpus_v10.json.gz codit2027_analysis_plan.json results_v10.json
    CODIT_DEV=1 ... for a reduced-resampling development run (numbers not final).

Requires core_v10_parts.py (null model, backbone, complexity, occupation families, salary model:
the same functions as the Nov 24 pipeline) and onet_map_v4.py in the same folder.
"""
import sys, os, json, gzip, hashlib, math, time, itertools, collections, warnings
import numpy as np, pandas as pd, networkx as nx
from scipy.stats import spearmanr, norm
import statsmodels.api as sm
import community as community_louvain
warnings.filterwarnings('ignore')
HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS_FILE, PLAN_FILE, OUT = sys.argv[1:4]
PLAN = json.load(open(PLAN_FILE)); AM = PLAN['amendments'][-1]; assert AM['n'] == 3, 'amendment 3 must be committed first'
HY = next(a for a in PLAN['amendments'] if a['n'] == 2)['hybrid']   # hybrid index as defined in amendment 2
RAW = open(CORPUS_FILE, 'rb').read(); SHA = hashlib.sha256(RAW).hexdigest()
assert SHA == AM['corpus_sha256'], 'corpus does not match amendment 3'
CORPUS = json.loads(gzip.decompress(RAW)); df = pd.DataFrame(CORPUS['postings'])
ns = {}; exec(open(os.path.join(HERE, 'onet_map_v4.py')).read(), ns); SKILLS = sorted(ns['ONET_SKILLS_MAP']); assert len(SKILLS) == 35
sys.path.insert(0, HERE); import core_v10_parts as core; core.SKILLS = SKILLS   # null model, backbone, complexity, families, salary model
from core_v10_parts import *

PP = PLAN['parameters']; DEV = os.environ.get('CODIT_DEV') == '1'
N_NULL, N_NULL_GRAPH, N_NULL_STORE = (200, 30, 10) if DEV else (PP['N_NULL'], PP['N_NULL_GRAPH'], PP['N_NULL_STORE'])
N_NULL_RESAMPLE, N_BOOT, N_SPLIT = (40, 4, 4) if DEV else (PP['N_NULL_RESAMPLE'], PP['N_BOOT'], PP['N_SPLIT'])
SEED, TAU_PLAN = PP['SEED'], PP['tau']; TAUS = [0.25, 0.30, 0.40]; ALPHAS = HY['alpha_grid']; A0 = HY['alpha_primary']
PASS = {'t1': 0.5, 't2': 0.8, 't3': 0.7, 't4': 0.5, 't5': 0.05}
STRATA = ['USAJobs', 'Jooble']; FOCUS = ['Complex Problem Solving', 'Instructing', 'Programming']
T0 = time.time(); log = lambda *a: print(f'[{(time.time() - T0) / 60:5.1f} min]', *a, flush=True)
TAU = TAU_PLAN

# ── metrics ──────────────────────────────────────────────────────────────────
def dbc_of(Bx, nc, tau=TAU_PLAN):
    return nx.betweenness_centrality(backbone(Bx, SKILLS, validated_pairs(Bx, nc), tau=tau), weight='dist')
def sci_of(Bx, occ, n_full):
    c = complexity(Bx, occ, min_n=max(10, round(30 * Bx.shape[0] / n_full)))
    return {s: c['sci'].get(s, np.nan) for s in SKILLS} if c else {s: np.nan for s in SKILLS}
def minmax(d):
    v = np.array([d[s] if np.isfinite(d[s]) else np.nan for s in SKILLS], float)
    lo, hi = np.nanmin(v), np.nanmax(v)
    out = (v - lo) / (hi - lo) if hi > lo else np.zeros_like(v)
    return dict(zip(SKILLS, np.nan_to_num(out, nan=0.0)))
def hybrid(dbc, sci, alpha):
    """H~_j = dBC~_j^alpha * SCI~_j^(1-alpha), min-max over the 35 skills (missing SCI -> 0)."""
    a, b = minmax(dbc), minmax(sci); return {s: (a[s] ** alpha) * (b[s] ** (1 - alpha)) for s in SKILLS}
def hraw(dbc, sci): return {s: dbc[s] * max(0.0, sci[s]) if np.isfinite(sci[s]) else 0.0 for s in SKILLS}

def all_metrics(Bx, occ, nc, n_full):
    G = ppmi_graph(Bx, SKILLS); dbc = dbc_of(Bx, nc); sci = sci_of(Bx, occ, n_full)
    return {'Frequency (reference)': dict(zip(SKILLS, Bx.sum(0).astype(float))),
            'BC, PPMI as length (v1)': nx.betweenness_centrality(G, weight='ppmi'),
            'BC, 1/PPMI as length': nx.betweenness_centrality(G, weight='dist'),
            "Brokerage, −Burt's C (v1)": {s: -c for s, c in burt_constraint(G).items()},
            'dBC, curveball backbone': dbc, 'SCI, Fitness–Complexity': sci,
            'H = dBC × max(0, SCI)': hraw(dbc, sci), 'H~ (alpha = 0.50)': hybrid(dbc, sci, A0)}
HT = 'H~ (alpha = 0.50)'
def top4(d): return [s for s, v in sorted(d.items(), key=lambda x: -x[1] if np.isfinite(x[1]) else 1e9)[:4] if np.isfinite(v) and v > 0]
def rank_of(d, s):
    order = sorted(SKILLS, key=lambda k: -(d[k] if np.isfinite(d[k]) else -1e9)); return order.index(s) + 1

def network_profile(B, seed, n_null=N_NULL):
    """Descriptive structure of one incidence matrix: PPMI network, null, backbone at each tau."""
    N = B.shape[0]; G = ppmi_graph(B, SKILLS); part = community_louvain.best_partition(G, weight='ppmi', random_state=0)
    comps = list(nx.connected_components(G)); H_ = G.subgraph(max(comps, key=len))
    bc1, bc2 = nx.betweenness_centrality(G, weight='ppmi'), nx.betweenness_centrality(G, weight='dist')
    conv = spearmanr([bc1[s] for s in SKILLS], [bc2[s] for s in SKILLS])
    NC = null_cooc(B, n_null, seed=seed)[0].astype(float); Z = validated_pairs(B, NC); iu = np.triu_indices(35, 1)
    out = dict(n=int(N), skills_per_posting=float(B.sum(1).mean()), edges=G.number_of_edges(), density=nx.density(G),
               apl=nx.average_shortest_path_length(H_), connected=len(comps) == 1, Q=community_louvain.modularity(part, G, weight='ppmi'),
               bc_conv_rho=float(conv.correlation), bc_conv_p=float(conv.pvalue),
               sig_pos_pairs=int(np.nansum(norm.sf(Z[iu]) < ALPHA_FWER)), backbone={})
    for t in TAUS:
        D = backbone(B, SKILLS, Z, tau=t); d = nx.betweenness_centrality(D, weight='dist')
        out['backbone'][str(t)] = dict(edges=D.number_of_edges(), density=nx.density(D), reciprocity=nx.reciprocity(D) if D.number_of_edges() else 0.0,
                                       components=nx.number_weakly_connected_components(D), dbc=d, outdeg=dict(D.out_degree()), indeg=dict(D.in_degree()),
                                       n_brokers=int(sum(v > 0 for v in d.values())))
    return out, NC

def analyze(stratum, labels, seed, harness=True, sub=None):
    t0 = time.time()
    sub = df[df.source == stratum] if sub is None else sub
    sub = sub[sub[labels].str.len() > 0].reset_index(drop=True)
    B = incidence([set(x) for x in sub[labels]], SKILLS); N = B.shape[0]; OCC = np.array([family(t) for t in sub.title], dtype=object)
    R = dict(stratum=stratum, labels=labels, n=N, freq=dict(zip(SKILLS, B.sum(0).astype(int))))
    R['net'], NC = network_profile(B, seed)
    CX = complexity(B, OCC); R['sci'] = {s: CX['sci'].get(s, np.nan) for s in SKILLS} if CX else {s: np.nan for s in SKILLS}
    R['n_families'] = len(CX['families']) if CX else 0; R['oci'] = CX['oci'] if CX else {}
    dbc = R['net']['backbone'][str(TAU_PLAN)]['dbc']
    R['H~'] = {str(a): hybrid(dbc, R['sci'], a) for a in ALPHAS}
    if not harness: log(f'{stratum} {labels} n={N:,} (descriptive) {time.time() - t0:.0f}s'); return R
    R['sal'] = salary_model(sub, B)
    rng = np.random.default_rng(seed); full = all_metrics(B, OCC, NC, N); R['full'] = full; M = list(full)
    res = {m: collections.defaultdict(list) for m in M}; boot_top = {m: collections.Counter() for m in M}; cps_top2 = []
    _, STORE = null_cooc(B, N_NULL_STORE, seed=seed + 77, store=N_NULL_STORE)
    for k in range(N_NULL_STORE):
        v = all_metrics(STORE[k], OCC, NC, N)
        for m in M: res[m]['null'].append(v[m])
    for b in range(N_BOOT):
        idx = rng.integers(0, N, N); Bb = B[idx]; nc = null_cooc(Bb, N_NULL_RESAMPLE, seed=seed + 1000 + b)[0].astype(float)
        v = all_metrics(Bb, OCC[idx], nc, N)
        for m in M: res[m]['boot'].append(rho(full[m], v[m], SKILLS)); boot_top[m].update(top4(v[m]))
        cps_top2.append(rank_of(v[HT], 'Complex Problem Solving') <= 2 and v[HT]['Complex Problem Solving'] > 0)
    for b in range(N_SPLIT):
        perm = rng.permutation(N); h1, h2 = perm[: N // 2], perm[N // 2:]
        n1 = null_cooc(B[h1], N_NULL_RESAMPLE, seed=seed + 3000 + b)[0].astype(float); n2 = null_cooc(B[h2], N_NULL_RESAMPLE, seed=seed + 5000 + b)[0].astype(float)
        v1, v2 = all_metrics(B[h1], OCC[h1], n1, N), all_metrics(B[h2], OCC[h2], n2, N)
        for m in M: res[m]['split'].append(rho(v1[m], v2[m], SKILLS))
    rows = []
    for m in M:
        nm = {s: np.nanmean([d.get(s, np.nan) for d in res[m]['null']]) for s in SKILLS}
        t1 = 0.0 if np.nanstd(list(nm.values())) == 0 else rho(full[m], nm, SKILLS)
        keys = [s for s in SKILLS if np.isfinite(full[m].get(s, np.nan)) and np.isfinite(R['sal']['prem'][s])]
        t5 = spearmanr([full[m][s] for s in keys], [R['sal']['prem'][s] for s in keys])
        tp = top4(full[m])
        above = float(np.mean([full[m][s] > np.nanpercentile([d.get(s, np.nan) for d in res[m]['null']], 95) for s in tp])) if tp else 0.0
        rows.append({'metric': m, 'T1 rho vs null': t1, 'T1 top-4 above null 95th': above, 'T2 bootstrap rho': float(np.nanmedian(res[m]['boot'])),
                     'T3 split-half rho': float(np.nanmedian(res[m]['split'])), 'T5 rho with salary premium': float(t5.correlation), 'T5 p': float(t5.pvalue),
                     'top-4': ', '.join(tp)})
    R['score'] = pd.DataFrame(rows).set_index('metric')
    R['boot_top4'] = {m: {s: c / N_BOOT for s, c in boot_top[m].most_common()} for m in M}
    R['cps_top2_share'] = float(np.mean(cps_top2))
    log(f'{stratum} {labels} n={N:,} harness done in {(time.time() - t0) / 60:.1f} min')
    return R

def apply_pass(sc):
    sc = sc.copy()
    sc['T1 pass'] = (sc['T1 rho vs null'] < PASS['t1']) & (sc['T1 top-4 above null 95th'] == 1)
    sc['T2 pass'] = sc['T2 bootstrap rho'] >= PASS['t2']; sc['T3 pass'] = sc['T3 split-half rho'] >= PASS['t3']
    sc['T4 pass'] = sc['T4 USAJobs-Jooble rho'] >= PASS['t4']
    sc['T5 pass'] = (sc['T5 rho with salary premium'] > 0) & (sc['T5 p'] < PASS['t5'])
    sc['tests passed'] = sc[[f'T{i} pass' for i in range(1, 6)]].sum(1); return sc

# ── 1. corpus and labels ────────────────────────────────────────────────────
OUTD = dict(corpus_sha256=SHA, dev=DEV, params=dict(N_NULL=N_NULL, N_BOOT=N_BOOT, N_SPLIT=N_SPLIT, N_NULL_RESAMPLE=N_NULL_RESAMPLE, SEED=SEED))
df['mapped'] = df.onet_clean.str.len() > 0
df['month'] = df.first_seen.str[:7]
OUTD['corpus'] = dict(n=len(df), by_source=df.source.value_counts().to_dict(), by_domain=df.domain.value_counts().to_dict(),
                      mapped_rate=df.groupby('source').mapped.mean().to_dict(),
                      skills_per_mapped=df[df.mapped].groupby('source').onet_clean.apply(lambda x: np.mean([len(v) for v in x])).to_dict(),
                      stored_mapped_rate=df.groupby('source').onet_stored.apply(lambda x: np.mean([len(v) > 0 for v in x])).to_dict(),
                      stored_skills_per_posting=df.groupby('source').onet_stored.apply(lambda x: np.mean([len(v) for v in x])).to_dict(),
                      by_month_source=df.groupby(['month', 'source']).size().unstack(fill_value=0).to_dict())
for s in STRATA:
    d = df[(df.source == s) & df.mapped]; n = len(d)
    OUTD['corpus'][f'share_{s}'] = {k: sum(k in L for L in d.onet_clean) / n for k in SKILLS}
log('corpus', OUTD['corpus']['by_source'], 'mapped', OUTD['corpus']['mapped_rate'])

# ── 2. primary analyses with the harness (clean labels, each source) ────────
RES = {s: analyze(s, 'onet_clean', SEED + 10 * i) for i, s in enumerate(STRATA)}
U, J = RES['USAJobs'], RES['Jooble']
for m in U['full']:
    a, b = J['full'][m], U['full'][m]
    flat = any(np.nanstd([d.get(s, np.nan) for s in SKILLS]) == 0 for d in (a, b))
    t4 = np.nan if flat else rho(a, b, SKILLS)
    for R_ in (U, J): R_['score'].loc[m, 'T4 USAJobs-Jooble rho'] = t4
for R_ in (U, J): R_['score'] = apply_pass(R_['score'])

# skill-level rule from the frozen plan (unchanged): top-4 dBC broker in BOTH strata and in >= 75% of bootstraps
DB = 'dBC, curveball backbone'
rule = {s: all(s in top4(R_['full'][DB]) and R_['boot_top4'][DB].get(s, 0) >= 0.75 for R_ in (U, J)) for s in SKILLS}
OUTD['skill_rule_passers'] = [s for s, ok in rule.items() if ok]
# amendment-2 CPS criterion: top-2 by H~ in >= 75% of USAJobs bootstraps AND H~ passes T2 and T3 in USAJobs
OUTD['cps_criterion'] = dict(top2_share_usajobs=U['cps_top2_share'], top2_share_jooble=J['cps_top2_share'],
                             ht_T2_usajobs=bool(U['score'].loc[HT, 'T2 pass']), ht_T3_usajobs=bool(U['score'].loc[HT, 'T3 pass']))
OUTD['cps_criterion']['met'] = OUTD['cps_criterion']['top2_share_usajobs'] >= 0.75 and OUTD['cps_criterion']['ht_T2_usajobs'] and OUTD['cps_criterion']['ht_T3_usajobs']

# ── 3. sensitivity: pooled and stored labels (descriptive) ──────────────────
SENS = {'pooled_clean': analyze('Pooled', 'onet_clean', SEED + 200, harness=False, sub=df),
        'pooled_stored': analyze('Pooled', 'onet_stored', SEED + 210, harness=False, sub=df),
        'usajobs_stored': analyze('USAJobs', 'onet_stored', SEED + 220, harness=False)}

# ── 4. monthly windows (descriptive) ────────────────────────────────────────
MONTHS = sorted(df.month.unique()); MON = {}
for s in STRATA:
    for i, mth in enumerate(MONTHS):
        d = df[(df.source == s) & (df.month == mth)]
        if len(d) == 0: continue
        R_ = analyze(s, 'onet_clean', SEED + 400 + 10 * i + (0 if s == 'USAJobs' else 5), harness=False, sub=d)
        bb = R_['net']['backbone'][str(TAU_PLAN)]; ht = R_['H~'][str(A0)]
        MON[f'{s}|{mth}'] = dict(postings=len(d), match_rate=float(d.mapped.mean()), skills_per_mapped=R_['net']['skills_per_posting'],
                                 backbone_edges=bb['edges'], backbone_density=bb['density'], reciprocity=bb['reciprocity'], n_brokers=bb['n_brokers'],
                                 ht_focus={k: ht[k] for k in FOCUS}, ht_rank_cps=rank_of(ht, 'Complex Problem Solving') if ht['Complex Problem Solving'] > 0 else None,
                                 dbc_focus={k: bb['dbc'][k] for k in FOCUS}, top2_ht=sorted(ht, key=lambda k: -ht[k])[:2])
log('monthly windows done')

# ── 5. commercial themes (descriptive): TF-IDF + NMF, k = 7, on all Jooble postings ──
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import NMF
jt = df[df.source == 'Jooble']; txt = (jt.title.fillna('') + ' ' + jt.description.fillna('')).str.lower()
vec = TfidfVectorizer(max_features=5000, stop_words='english', min_df=5, max_df=0.5, ngram_range=(1, 1))
X = vec.fit_transform(txt); nmf = NMF(n_components=7, random_state=0, init='nndsvd', max_iter=400); W = nmf.fit_transform(X)
terms = np.array(vec.get_feature_names_out()); lab = W.argmax(1); lab[W.max(1) == 0] = -1
THEMES = [dict(top_terms=list(terms[nmf.components_[k].argsort()[::-1][:5]]), n=int((lab == k).sum()), share=float((lab == k).mean())) for k in range(7)]
THEMES.sort(key=lambda t: -t['n']); log('themes done')

# ── 6. checks quoted in the paper ──
STAB = {}
for s_ in STRATA:
    sub = df[(df.source == s_) & df.mapped].reset_index(drop=True)
    B = incidence([set(x) for x in sub.onet_clean], SKILLS); occ = np.array([family(t) for t in sub.title], dtype=object)
    base = complexity(B, occ, 30); STAB[s_] = {}
    for thr in (20, 50, 75):
        c = complexity(B, occ, thr)
        if c: STAB[s_][thr] = dict(families=len(c['families']), mor_rho=rho(base['sci_mor'], c['sci_mor'], SKILLS), fc_rho=rho(base['sci'], c['sci'], SKILLS))
OUTD['complexity_stability'] = STAB

# ── save ────────────────────────────────────────────────────────────────────
def pack(R_):
    o = {k: v for k, v in R_.items() if k not in ('score', 'full', 'sal')}
    if 'score' in R_: o['score'] = R_['score'].reset_index().to_dict('records'); o['full'] = R_['full']
    if 'sal' in R_: o['sal'] = R_['sal']
    return o
OUTD.update(primary={s: pack(R_) for s, R_ in RES.items()}, sensitivity={k: pack(v) for k, v in SENS.items()}, monthly=MON, themes=THEMES,
            runtime_min=(time.time() - T0) / 60)
json.dump(OUTD, open(OUT, 'w'), default=lambda o: o.item() if hasattr(o, 'item') else (None if o != o else str(o)), indent=1)
log('saved', OUT)
for s, R_ in RES.items():
    print(f'\n== {s} ==\n', R_['score'][['T1 rho vs null', 'T1 top-4 above null 95th', 'T2 bootstrap rho', 'T3 split-half rho', 'T4 USAJobs-Jooble rho',
                                       'T5 rho with salary premium', 'T5 p', 'tests passed', 'top-4']].round(3).to_string())
print('\nSkill-level rule passers:', OUTD['skill_rule_passers'], '\nCPS criterion:', OUTD['cps_criterion'])
