"""Month-by-month structural profile per source stratum (plan amendment 2; descriptive, no pass/fail).

  python profile_windows.py <windows.json.gz> <out_dir> [labels=onet_clean|onet_stored]

Network functions are copied verbatim from CoDIT2027Pipeline.ipynb (the notebook whose outputs the
manuscript reports), so window numbers are comparable to the paper's single-snapshot numbers.
"""
import json, gzip, sys, os, time, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, networkx as nx
from scipy.stats import norm

WIN, OUTD = sys.argv[1], sys.argv[2]
LABELS = sys.argv[3] if len(sys.argv) > 3 else 'onet_clean'

from codit_core import *                                          # network functions (verbatim from the manuscript notebook)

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
