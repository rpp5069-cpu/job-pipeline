"""Small-multiples figure for the monthly profile (amendment 2).

  python make_monthly_figure.py <monthly_profile_onet_clean.json> <out_prefix> [1x4|2x2]

1x4 spans both IEEE columns (7.16 in); 2x2 fits one column (3.5 in) and leaves the data note to the caption.
"""
import json, sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

prof = json.load(open(sys.argv[1])); OUT = sys.argv[2]
LAYOUT = sys.argv[3] if len(sys.argv) > 3 else '1x4'
rows = prof['rows']
months = sorted({r['month'] for r in rows})
lab = {m: ['Jul', 'Aug', 'Sep', 'Oct', 'Nov'][i] if i < 5 else m for i, m in enumerate(months)}
SRC = {'Jooble': dict(color='#2a78d6', marker='o', label='Jooble (commercial)'),
       'USAJobs': dict(color='#eb6834', marker='s', label='USAJOBS (federal)')}
FOCUS = {'Complex Problem Solving': '-', 'Instructing': '--', 'Programming': ':'}

plt.rcParams.update({'font.family': 'serif', 'font.size': 7.5, 'axes.titlesize': 8, 'axes.labelsize': 7.5,
                     'xtick.labelsize': 7, 'ytick.labelsize': 7, 'legend.fontsize': 6.5, 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.grid': True, 'grid.color': '#e6e5e1', 'grid.linewidth': 0.5})
if LAYOUT == '2x2':
    fig, axs = plt.subplots(2, 2, figsize=(3.5, 3.1), constrained_layout=True); axs = axs.ravel()
else:
    fig, axs = plt.subplots(1, 4, figsize=(7.16, 1.9), constrained_layout=True)
x = list(range(len(months)))
def series(src, key):
    d = {r['month']: r for r in rows if r['source'] == src}
    return [d[m][key] if m in d else None for m in months]

panels = [('match_rate', '(a) O*NET match rate', lambda v: 100 * v, '%', (0, 100)),
          ('backbone_density', '(b) Backbone density', lambda v: v, '', (0, 0.05)),
          ('reciprocity', '(c) Reciprocity $r$', lambda v: v, '', (0, 1))]
for ax, (key, title, f, unit, ylim) in zip(axs[:3], panels):
    ax.set_ylim(*ylim)
    for src, st in SRC.items():
        ax.plot(x, [f(v) for v in series(src, key)], color=st['color'], marker=st['marker'], ms=3, lw=1.1, label=st['label'])
    ax.set_title(title, loc='left'); ax.set_xticks(x, [lab[m] for m in months])
    if unit: ax.set_ylabel(unit)

ax = axs[3]
d = {r['month']: r for r in rows if r['source'] == 'USAJobs'}
for sk, ls in FOCUS.items():
    ax.plot(x, [d[m]['focus'][sk]['H_blend'] for m in months], color=SRC['USAJobs']['color'], ls=ls, lw=1.1,
            marker=SRC['USAJobs']['marker'], ms=2.5)
ax.set_ylim(-0.03, 1.03); ax.set_title('(d) USAJOBS $\\tilde{H}$ ($\\alpha$=0.5)', loc='left'); ax.set_xticks(x, [lab[m] for m in months])
jz = sum(1 for r in rows if r['source'] == 'Jooble' and r['skills_dbc_nonzero'] == 0)
ax.text(0.03, 0.06, 'Instructing, Programming = 0', transform=ax.transAxes, fontsize=5.8, color='#52514e', va='bottom')
ax.text(0.03, 0.97, f'Jooble: no brokers ({jz}/{len(months)} months)', transform=ax.transAxes, fontsize=5.8, color=SRC['Jooble']['color'], va='top')
from matplotlib.lines import Line2D
h1 = [Line2D([], [], color=st['color'], marker=st['marker'], ms=3, lw=1.1, label=st['label']) for st in SRC.values()]
h2 = [Line2D([], [], color='#52514e', ls=ls, lw=1.0, label=sk) for sk, ls in FOCUS.items()]
if LAYOUT == '2x2':
    fig.legend(handles=h1 + h2, loc='lower center', ncol=2, frameon=False, bbox_to_anchor=(0.5, -0.17), fontsize=6)
else:
    fig.legend(handles=h1 + h2, loc='lower center', ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.13))
    note = 'Nov Jooble = Nov 2 and 9 only (API quota shortfall Nov 16-30). USAJOBS text harmonized to 600 characters. Labels: O*NET mapper v4.'
    fig.text(0.995, -0.2, note, ha='right', fontsize=6, color='#52514e')
for ext in ('pdf', 'png'):
    fig.savefig(f'{OUT}.{ext}', dpi=300, bbox_inches='tight')
print('saved', OUT)
