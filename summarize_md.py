"""Compact per-plan summary of a Maryland RG-ARR run.  Usage: python summarize_md.py results_md_rg [out.csv]
Columns: simID, MJN (= sum of the per-node avgScore column = sum of district gerrymander scores), cut (edges between districts),
DemSeats (USH12D > USH12R), nMB (districts with Black share ADJ_BLACK/ADJ_POP >= MAJ), maxPopDev,
EG, MM, PBseats, DE (positive = favours Democrats; same definitions as ARR_fast_4m.py) and
Pass4 (1 if |EG|<=0.08, |MM|<=0.05, PBseats = 4, |DE|<=0.3)."""
import sys, glob, os, math, pandas as pd, numpy as np
d = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else d.rstrip('/') + '_summary.csv'
MAJ = float(os.environ.get('MAJ', '0.500001'))
n = pd.read_csv('nodes_md_2012_onlyland.csv'); L = pd.read_csv('lines_md_2012_add_onlyland.csv'); idx = {u: i for i, u in enumerate(n.NAME)}
S = L.Source.map(idx).values; T = L.Target.map(idx).values; D = 8; avg = n.ADJ_POP.sum() / D
dv = n.USH12D.values.astype(float); rv = n.USH12R.values.astype(float)
def four(a):
    d = np.bincount(a, weights=dv, minlength=D); r = np.bincount(a, weights=rv, minlength=D); t = d + r
    s = d / t; T = t.sum(); sh = d.sum() / T
    wd = np.where(d > r, d - t / 2, d).sum(); wr = np.where(r > d, r - t / 2, r).sum(); eg = (wr - wd) / T
    mm = float(np.median(s) - s.mean()); pb = int((s > sh).sum())
    W = s > 0.5; nw = int(W.sum()); nl = D - nw
    if nl == 0: de = -1.0
    elif nw == 0: de = 1.0
    else: de = 2 / math.pi * (math.atan((1 - 2 * s[~W].mean()) / (nl / D)) - math.atan((2 * s[W].mean() - 1) / (nw / D)))
    return eg, mm, pb, de
rows = []
for f in sorted(glob.glob(d + '/solution/randomPlan_MD2010_4m_*.csv')):
    p = pd.read_csv(f).set_index('Node').reindex(n.NAME)
    a = p.District.values.astype(int)
    g = pd.DataFrame({'p': a, 'b': n.ADJ_BLACK.values, 't': n.ADJ_POP.values, 'd': dv, 'r': rv}).groupby('p').sum()
    rows.append((int(f.split('_')[-1][:-4]), p.avgScore.sum(), int((a[S] != a[T]).sum()), int((g.d > g.r).sum()),
                 int(((g.b / g.t) >= MAJ).sum()), float(abs(g.t / avg - 1).max())) + four(a))
df = pd.DataFrame(rows, columns=['simID', 'MJN', 'cut', 'DemSeats', 'nMB', 'maxPopDev', 'EG', 'MM', 'PBseats', 'DE'])
df['Pass4'] = ((df.EG.abs() <= 0.08) & (df.MM.abs() <= 0.05) & (df.PBseats == D // 2) & (df.DE.abs() <= 0.3)).astype(int)
df.to_csv(out, index=False)
print('Pass4: %d of %d' % (df.Pass4.sum(), len(df)))
print(df.groupby(['Pass4', 'DemSeats']).size().to_string())
print('nMB>=2: %d of %d; max pop dev %.4f' % ((df.nMB >= 2).sum(), len(df), df.maxPopDev.max()))
print('wrote', out, len(rows), 'plans')
