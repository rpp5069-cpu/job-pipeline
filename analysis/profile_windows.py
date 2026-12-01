"""Month-by-month structural profile per source stratum (plan amendment 2; descriptive, no pass/fail).

  python profile_windows.py <windows.json.gz> <out_dir> [labels=onet_clean|onet_stored]

Network functions are copied verbatim from CoDIT2027Pipeline.ipynb (the notebook whose outputs the
manuscript reports), so window numbers are comparable to the paper's single-snapshot numbers.
"""
import json, gzip, math, random, itertools, re, sys, os, time, collections
import numpy as np, networkx as nx
from scipy.stats import norm

WIN, OUTD = sys.argv[1], sys.argv[2]
LABELS = sys.argv[3] if len(sys.argv) > 3 else 'onet_clean'
N_NULL, TAU, SEED, HYBRID_ALPHA = 1000, 0.30, 2027, 0.50       # plan "parameters"
ALPHA_FWER = 0.05 / 595
FOCUS = ['Complex Problem Solving', 'Instructing', 'Programming']

ONET_ID = ["Reading Comprehension","Active Listening","Writing","Speaking","Mathematics","Science","Critical Thinking",
 "Active Learning","Learning Strategies","Monitoring","Social Perceptiveness","Coordination","Persuasion","Negotiation",
 "Instructing","Service Orientation","Complex Problem Solving","Operations Analysis","Technology Design","Equipment Selection",
 "Installation","Programming","Operations Monitoring","Operation and Control","Equipment Maintenance","Troubleshooting",
 "Repairing","Quality Control Analysis","Judgment and Decision Making","Systems Analysis","Systems Evaluation","Time Management",
 "Management of Financial Resources","Management of Material Resources","Management of Personnel Resources"]
SKILLS = sorted(ONET_ID)                       # fixed 35-skill vocabulary in every window

OCC_FAMILY_RULES = [
 ("ML/AI Engineer", r"\b(machine learning|ml engineer|ai engineer|artificial intelligence|deep learning|nlp|computer vision|llm|generative ai)\b"),
 ("Data Scientist", r"\b(data scientist|research scientist|applied scientist|quantitative researcher)\b"),
 ("Data Engineer", r"\b(data engineer|etl|big data|data platform|pipeline engineer)\b"),
 ("BI Analyst/Developer", r"\b(bi |business intelligence|tableau|power bi|reporting analyst)\b"),
 ("Data Analyst", r"\b(data analyst|analytics specialist|quantitative analyst|statistical analyst)\b"),
 ("Cybersecurity", r"\b(security|cyber|infosec|information assurance|penetration|soc analyst|iam)\b"),
 ("DevOps/Cloud/Platform", r"\b(devops|cloud|sre|site reliability|platform engineer|kubernetes|aws|azure|infrastructure)\b"),
 ("Software Engineer/Dev", r"\b(software|developer|programmer|full stack|frontend|backend|web developer|java|python)\b"),
 ("Systems/Network Admin", r"\b(systems administrator|network engineer|network administrator|sysadmin|linux administrator)\b"),
 ("Systems Analyst/Architect", r"\b(systems analyst|solutions architect|enterprise architect|technical architect|it architect)\b"),
 ("Database Admin/Architect", r"\b(database|dba|sql server|oracle)\b"),
 ("IT Specialist", r"\b(it specialist|information technology specialist|2210|technical support|help desk|desktop support)\b"),
 ("Product Manager", r"\b(product manager|product owner|product lead)\b"),
 ("Project/Program Manager", r"\b(project manager|program manager|scrum master|agile coach|delivery manager)\b"),
 ("Management/Program Analyst", r"\b(management analyst|program analyst|management and program|policy analyst|operations research)\b"),
 ("Business/Operations Analyst", r"\b(business analyst|operations analyst|process analyst|functional analyst)\b"),
 ("Operations/Supply Chain Mgr", r"\b(operations manager|supply chain|logistics|procurement|warehouse|inventory)\b"),
 ("Financial/Accounting Analyst", r"\b(financial|finance|accountant|accounting|auditor|budget|controller|actuary|credit)\b"),
 ("Marketing/Sales Manager", r"\b(marketing|sales|account executive|brand manager|business development|growth)\b"),
 ("HR/Talent Specialist", r"\b(human resources|hr |recruiter|talent|people operations|compensation)\b"),
 ("Consultant/Strategy", r"\b(consultant|strategy|advisory|director|vice president|vp |chief)\b"),
 ("Healthcare/Clinical Informatics", r"\b(health|clinical|medical|nurse|hospital|biostatistic|epidemiolog)\b"),
 ("Engineering/Technical Lead", r"\b(engineer|engineering|scientist|analyst|specialist|manager)\b"),
]
def assign_occupation_family(title):
    t = re.sub(r"[^a-z0-9\s]+", " ", str(title or "").lower()).strip()
    for fam, pat in OCC_FAMILY_RULES:
        if re.search(pat, t): return fam
    return "Other"

# ---- verbatim from CoDIT2027Pipeline.ipynb ----
def incidence(sets, skills):
    si = {s: i for i, s in enumerate(skills)}
    B = np.zeros((len(sets), len(skills)), dtype=np.int32)
    for r, u in enumerate(sets):
        for s in u: B[r, si[s]] = 1
    return B
def cooc(B):
    C = B.T @ B
    return np.diag(C).astype(float), C.astype(float)
def curveball_chain(B, rng, burn_in=10, thin=2):
    rows = [set(np.flatnonzero(r)) for r in B]
    n, k = len(rows), B.shape[1]
    def trade(t):
        for _ in range(t):
            i, j = rng.randrange(n), rng.randrange(n)
            if i == j: continue
            a, b = rows[i], rows[j]
            ai, bj = a - b, b - a
            if not ai and not bj: continue
            pool = list(ai | bj); rng.shuffle(pool); com = a & b
            rows[i] = com | set(pool[:len(ai)]); rows[j] = com | set(pool[len(ai):])
    trade(burn_in * n)
    while True:
        trade(thin * n)
        M = np.zeros((n, k), dtype=np.int32)
        for r, u in enumerate(rows): M[r, list(u)] = 1
        yield M
def null_cooc(B, n_samples=500, seed=2027):
    rng = random.Random(seed); ch = curveball_chain(B, rng)
    return np.stack([cooc(next(ch))[1] for _ in range(n_samples)])
def validated_pairs(B, null_C):
    _, C = cooc(B); mu, sd = null_C.mean(0), null_C.std(0)
    with np.errstate(divide="ignore", invalid="ignore"): z = (C - mu) / sd
    np.fill_diagonal(z, 0); return z
def backbone(B, skills, z=None, tau=TAU):
    f, C = cooc(B); D = nx.DiGraph(); D.add_nodes_from(skills)
    for i, j in itertools.combinations(range(len(skills)), 2):
        if not (np.isfinite(z[i, j]) and norm.sf(z[i, j]) < ALPHA_FWER): continue
        for a, b in ((i, j), (j, i)):
            if f[a] == 0: continue
            cp = C[a, b] / f[a]
            if cp >= tau: D.add_edge(skills[b], skills[a], cp=cp, dist=-math.log(cp))
    return D
def directed_reciprocity(D):
    if D.number_of_edges() == 0: return 0.0
    return sum(1 for u, v in D.edges() if D.has_edge(v, u)) / D.number_of_edges()
def rca_matrix(occ, sets, skills, keep):
    oi = {o: i for i, o in enumerate(keep)}; si = {s: i for i, s in enumerate(skills)}
    X = np.zeros((len(keep), len(skills)))
    for o, u in zip(occ, sets):
        if o in oi:
            for s in u: X[oi[o], si[s]] += 1
    with np.errstate(divide="ignore", invalid="ignore"):
        R = (X / X.sum(1, keepdims=True)) / (X.sum(0) / X.sum())
    return np.nan_to_num(R) >= 1
def fitness_complexity(M, iters=200):
    M = M.astype(float); F = np.ones(M.shape[0]); Q = np.ones(M.shape[1])
    for _ in range(iters):
        Ft = M @ Q; denom = M.T @ (1.0 / np.maximum(F, 1e-12)); Qt = 1.0 / np.maximum(denom, 1e-12)
        F = Ft / Ft.mean(); Q = Qt / Qt.mean()
    q = np.log(np.maximum(Q, 1e-12)); sci = (q - q.mean()) / (q.std() if q.std() > 0 else 1.0)
    return np.log(np.maximum(F, 1e-12)), sci
def hybrid_brokerage_index(dbc, sci, alpha=HYBRID_ALPHA):
    keys = list(dbc)
    def mm(v):
        a = np.array(v, float); lo, hi = np.nanmin(a), np.nanmax(a)
        return np.zeros_like(a) if (not np.isfinite(lo) or hi == lo) else (a - lo) / (hi - lo)
    dn = dict(zip(keys, mm([dbc[k] for k in keys]))); sn = dict(zip(keys, mm([sci.get(k, 0.0) for k in keys])))
    return {k: float((dn[k] ** alpha) * (sn[k] ** (1 - alpha))) for k in keys}
# ---- end verbatim ----

W = json.load(gzip.open(WIN, 'rt')); meta = W['metadata']; P = {p['hash_id']: p for p in W['postings']}
stratum_total = collections.Counter(p['source'] for p in P.values())
rows, t0 = [], time.time()
for month, hs in meta['windows'].items():
    for src in ('Jooble', 'USAJobs'):
        ps = [P[h] for h in hs if P[h]['source'] == src]
        mapped = [p for p in ps if p[LABELS]]
        sets = [set(p[LABELS]) for p in mapped]
        B = incidence(sets, SKILLS)
        Z = validated_pairs(B, null_cooc(B, n_samples=N_NULL, seed=SEED))
        D = backbone(B, SKILLS, Z, tau=TAU)
        dbc = nx.betweenness_centrality(D, weight='dist')
        occ = [assign_occupation_family(p['title']) for p in mapped]
        fc = collections.Counter(o for o in occ if o != 'Other')
        min_fam = max(10, round(30 * len(ps) / stratum_total[src]))
        keep = [o for o, c in fc.items() if c >= min_fam]
        _, sci = fitness_complexity(rca_matrix(occ, sets, SKILLS, keep))
        H = hybrid_brokerage_index(dbc, dict(zip(SKILLS, sci)))
        # amendment 3: rank only non-zero values; ties at zero are 'unranked' (None), never ordered
        rank = lambda d: {k: (i + 1) for i, k in enumerate(sorted([x for x in d if d[x] > 0], key=lambda x: -d[x]))}
        rH, rD = rank(H), rank(dbc)
        top = lambda d: [k for k in sorted(d, key=lambda x: -d[x]) if d[k] > 0][:5]
        rows.append(dict(month=month, source=src, releases=sum(1 for r in meta['releases'] if r['month'] == month),
            postings=len(ps), mapped=len(mapped), match_rate=len(mapped) / max(len(ps), 1),
            match_rate_stored=sum(1 for p in ps if p['onet_stored']) / max(len(ps), 1),
            skills_present=int((B.sum(0) > 0).sum()), backbone_edges=D.number_of_edges(),
            backbone_density=nx.density(D), reciprocity=directed_reciprocity(D),
            occ_families=len(keep), min_family_size=min_fam,
            skills_dbc_nonzero=sum(1 for v in dbc.values() if v > 0), skills_H_nonzero=sum(1 for v in H.values() if v > 0),
            skills_per_posting=float(np.mean([len(s) for s in sets])) if sets else 0.0,
            top5_H_blend=top(H), top5_dBC=top(dbc),
            focus={s: dict(H_blend=round(H[s], 3), rank_H=rH.get(s), dBC=round(dbc[s], 4), rank_dBC=rD.get(s), SCI=round(float(sci[SKILLS.index(s)]), 3)) for s in FOCUS}))
        r = rows[-1]
        print(f"{month} {src:8} n={r['postings']:5} mapped={r['match_rate']:.1%} (stored {r['match_rate_stored']:.1%}) "
              f"E={r['backbone_edges']:3} dens={r['backbone_density']:.3f} r={r['reciprocity']:.3f} fams={r['occ_families']} "
              f"sk/post={r['skills_per_posting']:.2f} dBC>0={r['skills_dbc_nonzero']} "
              f"topH={r['top5_H_blend'][:3]}  [{time.time()-t0:.0f}s]", flush=True)
os.makedirs(OUTD, exist_ok=True)
json.dump(dict(labels=LABELS, n_null=N_NULL, tau=TAU, seed=SEED, rows=rows), open(os.path.join(OUTD, f'monthly_profile_{LABELS}.json'), 'w'), indent=1)
