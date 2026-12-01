# ═══ Core functions for the CoDIT 2027 pipeline (pasted into the notebook) ═══
import math, random, itertools, collections, re
import numpy as np, pandas as pd, networkx as nx
from scipy.stats import hypergeom, spearmanr, norm
import community as community_louvain
import statsmodels.api as sm
from numba import njit

ALPHA_FWER = 0.05 / 595          # Bonferroni over 35·34/2 skill pairs
TAU = 0.30                       # conditional-probability pruning for direction

def incidence(sets, skills):
    """Postings × skills 0/1 matrix."""
    si = {s: i for i, s in enumerate(skills)}
    B = np.zeros((len(sets), len(skills)), dtype=np.int32)
    for r, u in enumerate(sets):
        for s in u: B[r, si[s]] = 1
    return B

def cooc(B):
    """Skill frequencies f and co-occurrence counts C = BᵀB."""
    C = B.T @ B
    return np.diag(C).astype(float), C.astype(float)

# ── classical PPMI network (paper v1) ────────────────────────────────────────
def ppmi_graph(B, skills):
    n = B.shape[0]; f, C = cooc(B)
    G = nx.Graph(); G.add_nodes_from(skills)
    for i, j in itertools.combinations(range(len(skills)), 2):
        if C[i, j] > 0:
            v = math.log(C[i, j] * n / (f[i] * f[j]))
            if v > 0: G.add_edge(skills[i], skills[j], ppmi=v, dist=1 / v)
    return G

def burt_constraint(G, weight='ppmi'):
    """Burt's constraint, same implementation as the v1 analysis script."""
    out = {}
    tot = {u: sum(G[u][v][weight] for v in G[u]) for u in G}
    for i in G:
        nb = list(G[i])
        if not nb: out[i] = 1.0; continue
        p = {j: G[i][j][weight] / tot[i] for j in nb}
        c = 0.0
        for j in nb:
            ind = sum(p[q] * G[q][j][weight] / tot[q] for q in nb if q != j and G.has_edge(q, j))
            c += (p[j] + ind) ** 2
        out[i] = c
    return out

def validated_pairs(B, null_C):
    """z-score of each pair's observed co-occurrence against the exact null."""
    _, C = cooc(B); mu, sd = null_C.mean(0), null_C.std(0)
    with np.errstate(divide='ignore', invalid='ignore'):
        z = (C - mu) / sd
    np.fill_diagonal(z, 0)
    return z

def backbone(B, skills, z=None, tau=None, method='curveball'):
    """Directed backbone. Edge kept if pair is significantly positive under the null;
    oriented broad (upstream) -> specialised (downstream) when P(broad | specialised) >= tau
    (Carpanelli et al. 2026)."""
    tau = TAU if tau is None else tau
    n = B.shape[0]; f, C = cooc(B); D = nx.DiGraph(); D.add_nodes_from(skills)
    for i, j in itertools.combinations(range(len(skills)), 2):
        if method == 'hypergeom':
            sig = C[i, j] > 0 and hypergeom.sf(C[i, j] - 1, n, f[i], f[j]) < ALPHA_FWER
        else:
            sig = norm.sf(z[i, j]) < ALPHA_FWER
        if not sig: continue
        for a, b in ((i, j), (j, i)):
            cp = C[a, b] / f[a]                 # P(b | a): specialised a implies broader b
            if cp >= tau: D.add_edge(skills[b], skills[a], cp=cp, dist=-math.log(cp))
    return D

# ── economic complexity ──────────────────────────────────────────────────────
def rca_matrix(occ, sets, skills, keep):
    oi = {o: i for i, o in enumerate(keep)}; si = {s: i for i, s in enumerate(skills)}
    X = np.zeros((len(keep), len(skills)))
    for o, u in zip(occ, sets):
        if o in oi:
            for s in u: X[oi[o], si[s]] += 1
    with np.errstate(divide='ignore', invalid='ignore'):
        R = (X / X.sum(1, keepdims=True)) / (X.sum(0) / X.sum())
    return np.nan_to_num(R) >= 1

def fitness_complexity(M, iters=200):
    """Tacchella et al. (2012) nonlinear map. Returns (OCI, SCI) as logs, SCI standardised."""
    M = M.astype(float); F = np.ones(M.shape[0]); Q = np.ones(M.shape[1])
    for _ in range(iters):
        Ft, Qt = M @ Q, 1.0 / (M.T @ (1.0 / F))
        F, Q = Ft / Ft.mean(), Qt / Qt.mean()
    q = np.log(Q)
    return np.log(F), (q - q.mean()) / q.std()

def mor_sci(M):
    """Method of Reflection limit = 2nd eigenvector of the skill projection (Hidalgo & Hausmann 2009)."""
    M = M.astype(float); kc, kp = M.sum(1), M.sum(0)
    Kp = (M.T / kp[:, None]) @ (M / kc[:, None])
    w, v = np.linalg.eig(Kp); idx = np.argsort(-w.real)
    sci = v[:, idx[1]].real
    if np.corrcoef(sci, kp)[0, 1] > 0: sci = -sci
    return (sci - sci.mean()) / sci.std(), w.real[idx]

def rank_dict(d):
    return {k: r for r, (k, _) in enumerate(sorted(d.items(), key=lambda x: -x[1]), 1)}

def rho(a, b, keys):
    keys = [k for k in keys if k in a and k in b and np.isfinite(a[k]) and np.isfinite(b[k])]
    return spearmanr([a[k] for k in keys], [b[k] for k in keys]).correlation

# ── exact size-preserving null: curveball (Strona et al. 2014), compiled with numba ──

def to_bits(B):
    w = (1 << np.arange(B.shape[1], dtype=np.int64)).astype(np.int64)
    return (B.astype(np.int64) * w).sum(1).astype(np.int64)

def from_bits(bits, k):
    return ((bits[:, None] >> np.arange(k, dtype=np.int64)) & 1).astype(np.int32)

@njit(cache=True)
def _popcount(x):
    c = 0
    while x:
        x &= x - 1; c += 1
    return c

@njit(cache=True)
def _trades(bits, n_trades, k):
    n = bits.shape[0]; pool = np.empty(k, np.int64)
    for _ in range(n_trades):
        i = np.random.randint(n); j = np.random.randint(n)
        if i == j: continue
        a = bits[i]; b = bits[j]; da = a & ~b; db = b & ~a
        if da == 0 or db == 0: continue
        m = 0; u = da | db
        for s in range(k):
            if (u >> s) & 1: pool[m] = s; m += 1
        for t in range(m - 1, 0, -1):
            r = np.random.randint(t + 1); tmp = pool[t]; pool[t] = pool[r]; pool[r] = tmp
        na = _popcount(da); com = a & b; x = com; y = com
        for t in range(m):
            if t < na: x |= np.int64(1) << pool[t]
            else: y |= np.int64(1) << pool[t]
        bits[i] = x; bits[j] = y

@njit(cache=True)
def _cooc(bits, k):
    C = np.zeros((k, k), np.int32); idx = np.empty(k, np.int64)
    for r in range(bits.shape[0]):
        x = bits[r]; m = 0
        for s in range(k):
            if (x >> s) & 1: idx[m] = s; m += 1
        for a in range(m):
            C[idx[a], idx[a]] += 1
            for b in range(a + 1, m):
                C[idx[a], idx[b]] += 1; C[idx[b], idx[a]] += 1
    return C

@njit(cache=True)
def _seed(s):
    np.random.seed(s)

def null_cooc(B, n_samples, seed, burn_in=10, thin=2, store=0):
    """Return (n_samples x k x k co-occurrence counts, list of stored null incidence matrices)."""
    k = B.shape[1]; bits = to_bits(B).copy(); n = len(bits); _seed(seed)
    _trades(bits, burn_in * n, k)
    out = np.empty((n_samples, k, k), np.int32); kept = []
    for s in range(n_samples):
        _trades(bits, thin * n, k); out[s] = _cooc(bits, k)
        if s < store: kept.append(from_bits(bits.copy(), k))
    return out, kept

FAMILIES = [
 ("ML/AI Engineer", r"machine learning|\bml\b|mlops|\bai\b.*engineer|generative ai|genai|llm|deep learning|nlp|computer vision|artificial intelligence"),
 ("Applied/Research Scientist", r"applied scientist|research scientist|ai researcher|scientist"), ("Data Scientist", r"data scien"),
 ("Data Engineer", r"data engineer|analytics engineer|etl|data architect|big data"),
 ("BI Analyst/Developer", r"business intelligence|\bbi\b|power bi|tableau|reporting analyst"),
 ("Data Analyst", r"data analyst|analytics analyst|business data|statistician"), ("Quantitative Analyst", r"quant|operations research|risk analyst|actuar"),
 ("Financial/Budget Analyst", r"financ|budget|accountant|accounting|auditor|treasury|investment"),
 ("Cybersecurity", r"cyber|security|infosec|soc analyst|penetration|vulnerab"),
 ("DevOps/Cloud/Platform", r"devops|cloud|platform engineer|site reliability|\bsre\b|aws|azure|kubernetes|infrastructure"),
 ("Network/Systems Admin", r"network|systems administrator|sysadmin|telecommunications"), ("Solutions/Systems Architect", r"architect"),
 ("Software Engineer/Developer", r"software|developer|full stack|fullstack|backend|back end|frontend|front end|programmer|java|python|\.net|web"),
 ("Hardware/Electrical Engineer", r"hardware|electrical|electronics|embedded|firmware"), ("Other Engineer", r"engineer"),
 ("IT Specialist", r"\bit\b|information technology|help desk|technical support"), ("Product Manager", r"product"),
 ("Program/Project Manager", r"program manager|project manager|programme|pmo|scrum|agile"),
 ("Business/Systems Analyst", r"business analyst|business systems|systems analyst|requirements"),
 ("Management/Program Analyst", r"program analyst|management analyst|management and program|policy analyst"),
 ("Consultant/Strategy", r"consult|strategy|strategist|advisor"), ("Operations Manager", r"operations|supply chain|logistics"),
 ("Marketing/Sales", r"marketing|sales|account executive|growth|brand"), ("HR/Administrative", r"human resources|\bhr\b|recruit|administrative|assistant"),
 ("Executive/Director", r"director|chief|vice president|\bvp\b|head of|executive"), ("General Manager", r"manager|supervis"),
 ("General Analyst", r"analyst"), ("Healthcare/Lab", r"clinical|nurse|medical|health|laboratory")]
FAM_RX = [(n, re.compile(rx)) for n, rx in FAMILIES]
def family(title):
    t = (title or '').lower(); return next((n for n, rx in FAM_RX if rx.search(t)), None)

def complexity(Bx, occ, min_n=30):
    occ = pd.Series(occ); vc = occ.dropna().value_counts(); keep = sorted(vc[vc >= min_n].index)
    if len(keep) < 6: return None
    X = np.stack([Bx[(occ == k).values].sum(0) for k in keep]).astype(float)
    with np.errstate(divide='ignore', invalid='ignore'):
        Mb = np.nan_to_num((X / X.sum(1, keepdims=True)) / (X.sum(0) / X.sum())) >= 1
    ok = Mb.sum(0) > 0; Mk = Mb[:, ok]
    if Mk.shape[1] < 6: return None
    oci, sci = fitness_complexity(Mk); sci_m, eig = mor_sci(Mk); sk = [s for s, o in zip(SKILLS, ok) if o]
    return dict(families=keep, M=Mk, sci=dict(zip(sk, sci)), sci_mor=dict(zip(sk, sci_m)), oci=dict(zip(keep, oci)), eig=eig,
                ubiq=dict(zip(sk, Mk.sum(0))), postings=int(occ.isin(keep).sum()))

def annual_salary(s):
    if not s or s == 'None' or '£' in str(s): return None
    t = str(s).replace(',', ''); nums = [float(x) * (1000 if k else 1) for x, k in re.findall(r'\$(\d+(?:\.\d+)?)(k?)', t)]
    if not nums or re.search(r'\b(WC|FB)\b', t): return None
    v = sum(nums) / len(nums)
    if re.search(r'per hour|PH\b', t): v *= 2080
    elif 'per month' in t: v *= 12
    elif 'per week' in t: v *= 52
    return v if 20_000 <= v <= 1_000_000 else None

def salary_model(sub, Bx):
    sal = sub['salary'].map(annual_salary).values; ok = pd.notna(sal)
    Bo = Bx[ok]; keep = [j for j in range(len(SKILLS)) if 0 < Bo[:, j].sum() < ok.sum()]
    X = pd.concat([pd.DataFrame(Bo[:, keep], columns=[SKILLS[j] for j in keep]),
                   pd.get_dummies(sub.loc[ok, 'domain'], drop_first=True, dtype=float).reset_index(drop=True)], axis=1)
    fit = sm.OLS(np.log(sal[ok].astype(float)), sm.add_constant(X)).fit(cov_type='HC1')
    prem = {s: (np.exp(fit.params[s]) - 1) if s in fit.params else np.nan for s in SKILLS}
    pv = {s: fit.pvalues[s] if s in fit.params else np.nan for s in SKILLS}
    return dict(prem=prem, p=pv, n=int(ok.sum()), coverage=float(ok.mean()), median=float(np.median(sal[ok].astype(float))), r2=float(fit.rsquared))

