"""Progress of the Louisiana ARR run.  Usage:  [MAJ=0.500001] python status_la.py [results_4m]
Also re-checks every saved plan: 6 districts, population +-5%, contiguity, >= NMB districts with Black share >= MAJ, four metrics."""
import sys, os, glob, time, math, statistics
import pandas as pd, networkx as nx
out = sys.argv[1] if len(sys.argv) > 1 else 'results_la'
nodes = pd.read_csv('nodes_la.csv')
MAJ = float(os.environ.get('MAJ', '0.500001'))
NMB = int(os.environ.get('NMB', '1'))
lines = pd.read_csv('lines_la.csv')
G = nx.Graph(); G.add_nodes_from(nodes.NAME); G.add_edges_from(zip(lines.Source, lines.Target))
popd = dict(zip(nodes.NAME, nodes.TOTPOP)); blkd = dict(zip(nodes.NAME, nodes.BLACK))
def structure(plan):  # population +-5%, contiguity, VRA, no duplicate/missing nodes
    ids = sorted(set(plan.values)); avg = nodes.TOTPOP.sum() / 6
    if len(ids) != 6 or len(plan) != len(nodes) or plan.index.duplicated().any(): return False, False, False
    pops = [sum(popd[u] for u in plan.index[plan.values == k]) for k in ids]
    bl = [sum(blkd[u] for u in plan.index[plan.values == k]) / p for k, p in zip(ids, pops)]
    return all(.95 * avg <= p <= 1.05 * avg for p in pops), all(nx.is_connected(G.subgraph(plan.index[plan.values == k])) for k in ids), sum(b >= MAJ for b in bl) >= NMB
vD = dict(zip(nodes.NAME, nodes.CON_D)); vR = dict(zip(nodes.NAME, nodes.CON_R))
def metrics(plan):  # plan: Series Node->District (same definitions as the paper's four_metrics; sign: + favours Democrats)
    ids = sorted(set(plan.values)); n = len(ids)
    d = [sum(vD[u] for u in plan.index[plan.values == k]) for k in ids]
    r = [sum(vR[u] for u in plan.index[plan.values == k]) for k in ids]
    t = [a + b for a, b in zip(d, r)]; s = [d[i] / t[i] for i in range(n)]; T = sum(t)
    wd = sum(d[i] - t[i] / 2 if d[i] > r[i] else d[i] for i in range(n)); wr = sum(r[i] - t[i] / 2 if r[i] > d[i] else r[i] for i in range(n))
    eg = (wr - wd) / T; mm = statistics.median(s) - sum(s) / n; sh = sum(d) / T
    pb = sum(1 for x in s if x + 0.5 - sh > 0.5)
    W = [x for x in s if x > 0.5]; L = [x for x in s if x <= 0.5]
    de = -1.0 if not L else (1.0 if not W else 2 / math.pi * (math.atan((1 - 2 * sum(L) / len(L)) * n / len(L)) - math.atan((2 * sum(W) / len(W) - 1) * n / len(W))))
    ok = abs(eg) < .08 and abs(mm) < .05 and pb == n / 2 and abs(de) < .3
    return eg, mm, pb, de, len(W), ok
proc = sorted(glob.glob(out + '/process/process_4m_*.csv')); sol = sorted(glob.glob(out + '/solution/randomPlan_LA_*.csv'))
if not proc: print('no process files yet in', out); sys.exit()
t0 = min(os.path.getmtime(f) - pd.read_csv(f).Time.iloc[-1] for f in proc)
print('elapsed %.2f h since first start | plans started %d | feasible plans %d' % ((time.time() - t0) / 3600, len(proc), len(sol)))
done = {os.path.basename(f).split('_')[-1][:-4] for f in sol}
tt = []; cur = []
for f in proc:
    sid = os.path.basename(f).split('_')[-1][:-4]; d = pd.read_csv(f)
    (tt if sid in done else cur).append((d.Time.iloc[-1], d.Trial.iloc[-1], d.Error.iloc[-1]))
if tt:
    x = sorted(a for a, _, _ in tt); print('time to feasible (min): best %.1f  median %.1f  worst %.1f' % (x[0] / 60, statistics.median(x) / 60, x[-1] / 60))
if cur:
    e = sorted(c for _, _, c in cur); print('unfinished: %d plans, current error best %.0f median %.0f worst %.0f' % (len(cur), e[0], statistics.median(e), e[-1]))
if sol:
    res = [metrics(pd.read_csv(f).set_index('Node').District) for f in sol]
    print('(four metrics for information only: %d of %d pass)' % (sum(r[5] for r in res), len(res)))
    st = [structure(pd.read_csv(f).set_index('Node').District) for f in sol]
    print('verified population +-5%%: %d, contiguous: %d, >= %d districts with Black share >= %s: %d (of %d)' % (sum(x[0] for x in st), sum(x[1] for x in st), NMB, MAJ, sum(x[2] for x in st), len(st)))
    from collections import Counter; c = Counter(r[4] for r in res); print('Democratic seats:', dict(sorted(c.items())))
