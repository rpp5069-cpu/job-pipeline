"""Pooled Jul-Nov 2026 analysis per source stratum for the manuscript tables (plan amendment 4).

  python pooled_profile.py <windows.json.gz> <out_dir> [labels=onet_clean|onet_stored]

Pooled corpus = union of the amendment-2 monthly windows (one record per hash_id, first-seen text, USAJobs text
harmonized to 600 characters per amendment 3). Strata: Jooble, USAJobs, and an 'All' reference row.
"""
import json, gzip, sys, os, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, networkx as nx
from scipy.stats import spearmanr
import community as community_louvain
from codit_core import *

WIN, OUTD = sys.argv[1], sys.argv[2]
LABELS = sys.argv[3] if len(sys.argv) > 3 else 'onet_clean'
TAUS = [0.25, 0.30, 0.40]
W = json.load(gzip.open(WIN, 'rt')); meta = W['metadata']; P = {p['hash_id']: p for p in W['postings']}
pooled = set().union(*map(set, meta['windows'].values()))

def rank_nonzero(d):
    return {k: i + 1 for i, k in enumerate(sorted([x for x in d if d[x] > 0], key=lambda x: -d[x]))}

def run(stratum):
    t0 = time.time()
    ps = [P[h] for h in pooled if stratum == 'All' or P[h]['source'] == stratum]
    mapped = [p for p in ps if p[LABELS]]
    sets = [set(p[LABELS]) for p in mapped]
    B = incidence(sets, SKILLS); freq = dict(zip(SKILLS, B.sum(0).astype(int).tolist()))
    # undirected PPMI graph
    G = ppmi_graph(B, SKILLS)
    lcc = G.subgraph(max(nx.connected_components(G), key=len)) if G.number_of_edges() else G
    part = community_louvain.best_partition(G, weight='ppmi', random_state=0) if G.number_of_edges() else {s: 0 for s in SKILLS}
    bc = nx.betweenness_centrality(G, weight='ppmi'); bc_inv = nx.betweenness_centrality(G, weight='dist')
    burt = burt_constraint(G, weight='ppmi')
    rho_conv = spearmanr([bc[s] for s in SKILLS], [bc_inv[s] for s in SKILLS])
    und = dict(edges=G.number_of_edges(), density=nx.density(G), components=nx.number_connected_components(G),
               apl_lcc=nx.average_shortest_path_length(lcc) if lcc.number_of_nodes() > 1 and lcc.number_of_edges() else None,
               lcc_nodes=lcc.number_of_nodes(), Q=community_louvain.modularity(part, G, weight='ppmi') if G.number_of_edges() else None,
               rho_bc_conventions=None if np.isnan(rho_conv.correlation) else float(rho_conv.correlation), rho_p=float(rho_conv.pvalue) if not np.isnan(rho_conv.pvalue) else None,
               top10_bc=[dict(skill=s, bc=round(bc[s], 3), bc_inv=round(bc_inv[s], 3), burt=round(burt[s], 3), freq=freq[s], share=round(freq[s] / len(mapped), 3))
                         for s in sorted(SKILLS, key=lambda x: -bc[x])[:10]])
    # directed backbone: one null, several tau
    Z = validated_pairs(B, null_cooc(B, n_samples=N_NULL, seed=SEED))
    dirs = {}
    for tau in TAUS:
        D = backbone(B, SKILLS, Z, tau=tau); dbc = nx.betweenness_centrality(D, weight='dist')
        dirs[str(tau)] = dict(edges=D.number_of_edges(), density=nx.density(D), reciprocity=directed_reciprocity(D),
                              weak_components=nx.number_weakly_connected_components(D), skills_dbc_nonzero=sum(1 for v in dbc.values() if v > 0),
                              top_dbc=[(s, round(dbc[s], 3)) for s in sorted(dbc, key=lambda x: -dbc[x]) if dbc[s] > 0][:6])
        if tau == TAU: D30, DBC = D, dbc
    # complexity
    occ = [assign_occupation_family(p['title']) for p in mapped]
    fc = collections.Counter(o for o in occ if o != 'Other'); keep = [o for o, c in fc.items() if c >= 30]
    M = rca_matrix(occ, sets, SKILLS, keep); _, sci = fitness_complexity(M); SCI = dict(zip(SKILLS, sci.tolist()))
    ubiq = dict(zip(SKILLS, M.sum(0).astype(int).tolist()))
    # hybrid
    Hprod = {s: DBC[s] * max(0.0, SCI[s]) for s in SKILLS}
    Ht = {a: hybrid_brokerage_index(DBC, SCI, alpha=a) for a in (0.25, 0.50, 0.75)}
    rH = rank_nonzero(Ht[0.50])
    hyb = [dict(skill=s, dbc=round(DBC[s], 3), sci=round(SCI[s], 2), H=round(Hprod[s], 4), **{f'Ht_{a}': round(Ht[a][s], 3) for a in Ht},
                out_deg=D30.out_degree(s), in_deg=D30.in_degree(s)) for s in sorted(rH, key=rH.get)][:10]
    out = dict(stratum=stratum, labels=LABELS, postings=len(ps), mapped=len(mapped), match_rate=len(mapped) / max(1, len(ps)),
               skills_per_posting=float(np.mean([len(s) for s in sets])), domains=dict(collections.Counter(p['domain'] for p in ps)),
               undirected=und, directed=dirs, occ_families=len(keep),
               top10_sci=[dict(skill=s, sci=round(SCI[s], 2), ubiquity=ubiq[s], dbc=round(DBC[s], 3), out_in=f'{D30.out_degree(s)}/{D30.in_degree(s)}')
                          for s in sorted(SKILLS, key=lambda x: -SCI[x])[:10]],
               hybrid_top10=hyb, focus={s: dict(dbc=round(DBC[s], 3), sci=round(SCI[s], 2), rank_Ht50=rH.get(s), freq=freq[s]) for s in FOCUS},
               seconds=round(time.time() - t0))
    print(f"{stratum:8} {LABELS}: n={len(ps):,} mapped={out['match_rate']:.1%} sk/post={out['skills_per_posting']:.2f} | "
          f"undirected E={und['edges']} dens={und['density']:.3f} Q={und['Q']} | backbone E={dirs['0.3']['edges']} dens={dirs['0.3']['density']:.3f} "
          f"r={dirs['0.3']['reciprocity']:.3f} dBC>0={dirs['0.3']['skills_dbc_nonzero']} | top H~ {[h['skill'] for h in hyb[:3]]} [{out['seconds']}s]", flush=True)
    return out

def themes(k=7):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.decomposition import NMF
    js = [P[h] for h in sorted(pooled) if P[h]['source'] == 'Jooble']
    docs = [f"{p['title'] or ''} {p['description'] or ''}" for p in js]
    tf = TfidfVectorizer(stop_words='english', max_features=2500, min_df=5, max_df=0.85); X = tf.fit_transform(docs)
    terms = np.array(tf.get_feature_names_out()); nmf = NMF(n_components=k, random_state=SEED, init='nndsvda', max_iter=300)
    Wm = nmf.fit_transform(X); dom = Wm.argmax(1)
    rows = [dict(terms=', '.join(terms[np.argsort(-nmf.components_[t])[:5]]), n=int((dom == t).sum())) for t in range(k)]
    rows.sort(key=lambda r: -r['n']); [r.update(share=round(r['n'] / len(docs), 3)) for r in rows]
    return dict(n_docs=len(docs), themes=rows)

res = dict(labels=LABELS, n_null=N_NULL, tau=TAU, taus=TAUS, seed=SEED, strata=[run(s) for s in ('USAJobs', 'Jooble', 'All')])
if LABELS == 'onet_clean': res['jooble_themes'] = themes()
os.makedirs(OUTD, exist_ok=True)
json.dump(res, open(os.path.join(OUTD, f'pooled_profile_{LABELS}.json'), 'w'), indent=1)
