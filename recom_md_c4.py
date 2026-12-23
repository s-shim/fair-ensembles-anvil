"""ReCom on Maryland 2012 with TWO hard constraints: >= 2 majority-Black districts AND all four partisan-fairness criteria (Pass4) at every step.
The starting plan must itself satisfy both (e.g. a passing ARR plan from results_4m).
Computes MJN, cut edges and the four metrics for every saved plan (no plan files are kept).
Usage: python recom_md_anvil.py SEED NSAVED BURN OUTCSV [START.csv]  (default start: the enacted plan)
  every 100th step is saved; the first BURN saved plans are discarded; NSAVED plans are written after that.
Metric conventions as in the paper: EG, MM, PB, DE in percent (EG and DE positive favours Republicans... see below),
Pass4 = |EG|<=8, |MM|<=5, PB==0, |DE|<=30."""
import sys, time, math, random, functools, numpy as np, pandas as pd, networkx as nx
from gerrychain import Graph, Partition, MarkovChain
from gerrychain.proposals import recom
from gerrychain.constraints import within_percent_of_ideal_population, Validator
from gerrychain.accept import always_accept
from gerrychain.updaters import Tally, cut_edges
from gerrychain.tree import bipartition_tree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import shortest_path

seed = int(sys.argv[1]); nsaved = int(sys.argv[2]); burn = int(sys.argv[3]); out = sys.argv[4]
random.seed(seed); np.random.seed(seed)
n = pd.read_csv('nodes_md_2012_onlyland.csv'); e = pd.read_csv('lines_md_2012_add_onlyland.csv')
names = list(n.NAME); idx = {a: i for i, a in enumerate(names)}
Dm = n.USH12D.values.astype(float); Rv = n.USH12R.values.astype(float)
S = np.array([idx[a] for a in e.Source]); T = np.array([idx[b] for b in e.Target])
N = len(names)
A = csr_matrix((np.ones(len(S)), (S, T)), shape=(N, N)); A = A + A.T; A.data[:] = 1

G = nx.Graph()
for r in n.itertuples():
    G.add_node(r.NAME, pop=float(r.ADJ_POP), blk=float(r.ADJ_BLACK), D=float(r.USH12D), Rv=float(r.USH12R), CD=str(r.CD))
for r in e.itertuples(): G.add_edge(r.Source, r.Target)
G = Graph.from_networkx(G)
upd = {'pop': Tally('pop'), 'blk': Tally('blk'), 'D': Tally('D'), 'Rv': Tally('Rv'), 'cut_edges': cut_edges}
cd = dict(zip(n.NAME, n.CD.astype(str)))
if len(sys.argv) > 5:   # optional starting plan (CSV with columns Node, District), e.g. an ARR plan
    st = pd.read_csv(sys.argv[5]); cd = dict(zip(st.Node, st.District.astype(str)))
P = Partition(G, {v: cd[v] for v in G.nodes}, upd)
nb = lambda p: sum(1 for d in p.parts if p['blk'][d] / p['pop'][d] >= 0.500001)
ideal = sum(P['pop'].values()) / len(P)
def four_ok(p):   # |EG|<=8, |MM|<=5, PB==0, |DE|<=30 (same definitions as metrics() below), computed from the district tallies
    ds_ = list(p.parts); d = np.array([p['D'][k] for k in ds_]); r = np.array([p['Rv'][k] for k in ds_])
    t = d + r; s = d / t; nd_ = len(ds_); Tt = t.sum()
    wd = np.where(d > r, d - t / 2, d); wr = np.where(r > d, r - t / 2, r)
    if abs(100 * (wr.sum() - wd.sum()) / Tt) > 8: return False
    if abs(100 * (np.median(s) - s.mean())) > 5: return False
    sh = d.sum() / Tt
    if abs(100 * (((s + 0.5 - sh) > 0.5).sum() / nd_ - 0.5)) > 1e-9: return False
    W = s > 0.5; L = ~W
    if W.all() or L.all(): return False
    fw, fl = W.sum() / nd_, L.sum() / nd_
    de = 100 * 2 / math.pi * (math.atan((1 - 2 * s[L].mean()) / fl) - math.atan((2 * s[W].mean() - 1) / fw))
    return abs(de) <= 30
cons = [within_percent_of_ideal_population(P, 0.05, pop_key='pop'), lambda p: nb(p) >= 2, four_ok]
prop = functools.partial(recom, pop_col='pop', pop_target=ideal, epsilon=0.05, node_repeats=2,
                         method=functools.partial(bipartition_tree, max_attempts=100))
def safe(p, rng=None, **k):
    try: return prop(p, **({'rng': rng} if rng is not None else {}))
    except RuntimeError: return p.flip({})

def mjn(lab):
    tot = 0
    for k in np.unique(lab):
        ix = np.where(lab == k)[0]; sub = A[ix][:, ix]
        d = shortest_path(sub, unweighted=True); tot += d.sum(1).min()
    return tot

def metrics(lab):
    ids = np.unique(lab)
    d = np.array([Dm[lab == k].sum() for k in ids]); r = np.array([Rv[lab == k].sum() for k in ids])
    t = d + r; s = d / t; nd_ = len(ids); Tt = t.sum()
    wd = np.where(d > r, d - t / 2, d); wr = np.where(r > d, r - t / 2, r)
    eg = 100 * (wr.sum() - wd.sum()) / Tt          # > 0: wasted votes weigh on Democrats (favours Republicans)
    mm = 100 * (np.median(s) - s.mean()); sh = d.sum() / Tt
    pb = 100 * (((s + 0.5 - sh) > 0.5).sum() / nd_ - 0.5)
    W = s > 0.5; L = ~W
    if W.all(): de = 100.
    elif L.all(): de = -100.
    else:
        fw, fl = W.sum() / nd_, L.sum() / nd_
        de = 100 * 2 / math.pi * (math.atan((1 - 2 * s[L].mean()) / fl) - math.atan((2 * s[W].mean() - 1) / fw))
    return -eg, mm, pb, -de, int(W.sum())              # EG and DE flipped to the paper's sign convention

steps = (burn + nsaved) * 100
ch = MarkovChain(safe, Validator(cons), always_accept, P, total_steps=steps)
rows = []; t0 = time.time()
for i, p in enumerate(ch):
    if i % 100: continue
    j = i // 100
    if j < burn: continue
    asg = dict(p.assignment.items()); keys = names if isinstance(next(iter(asg)), str) else list(range(N))
    ds = sorted(set(asg.values()), key=str); m = {d: k for k, d in enumerate(ds)}
    lab = np.array([m[asg[v]] for v in keys])
    eg, mm, pb, de, w = metrics(lab)
    pops = np.array([p['pop'][d] for d in ds]); dev = float(np.max(np.abs(pops - ideal) / ideal))
    ok = int(abs(eg) <= 8 and abs(mm) <= 5 and abs(pb) < 1e-9 and abs(de) <= 30)
    rows.append((seed * 100000 + j, mjn(lab), len(p['cut_edges']), w, nb(p), dev, eg, mm, pb, de, ok))
    if len(rows) % 200 == 0:
        print(len(rows), round(time.time() - t0), flush=True)
        pd.DataFrame(rows, columns=['simID', 'MJN', 'cut', 'DemSeats', 'nMB', 'maxPopDev', 'EG', 'MM', 'PB', 'DE', 'Pass4']).to_csv(out, index=False)
pd.DataFrame(rows, columns=['simID', 'MJN', 'cut', 'DemSeats', 'nMB', 'maxPopDev', 'EG', 'MM', 'PB', 'DE', 'Pass4']).to_csv(out, index=False)
print('done', len(rows), round(time.time() - t0), flush=True)
