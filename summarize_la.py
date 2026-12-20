"""Compact per-plan summary of a Louisiana RG-ARR run.  Usage: python summarize_la.py results_la_A [out.csv]
Columns: simID, MJN (= sum of the per-node avgScore column = sum of district gerrymander scores), cut (edges between districts),
DemSeats (CON_D > CON_R), nMB (districts with Black share >= MAJ), topBlack, maxPopDev."""
import sys, glob, os, pandas as pd, numpy as np
d = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else d.rstrip('/') + '_summary.csv'
MAJ = float(os.environ.get('MAJ', '0.500001'))
n = pd.read_csv('nodes_la.csv'); L = pd.read_csv('lines_la.csv'); idx = {u: i for i, u in enumerate(n.NAME)}
S = L.Source.map(idx).values; T = L.Target.map(idx).values; avg = n.TOTPOP.sum() / 6
rows = []
for f in sorted(glob.glob(d + '/solution/randomPlan_LA_*.csv')):
    p = pd.read_csv(f).set_index('Node').reindex(n.NAME)
    g = pd.DataFrame({'p': p.District.values, 'b': n.BLACK.values, 't': n.TOTPOP.values, 'd': n.CON_D.values, 'r': n.CON_R.values}).groupby('p').sum()
    a = p.District.values
    rows.append((int(f.split('_')[-1][:-4]), p.avgScore.sum(), int((a[S] != a[T]).sum()), int((g.d > g.r).sum()),
                 int(((g.b / g.t) >= MAJ).sum()), float((g.b / g.t).max()), float(abs(g.t / avg - 1).max())))
pd.DataFrame(rows, columns=['simID', 'MJN', 'cut', 'DemSeats', 'nMB', 'topBlack', 'maxPopDev']).to_csv(out, index=False)
print('wrote', out, len(rows), 'plans')
