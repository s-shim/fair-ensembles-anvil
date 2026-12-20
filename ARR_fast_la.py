"""RG-ARR sampler for Louisiana (6 districts): contiguity, population +-5% and NMB (default 1) majority-Black districts (Black share >= MAJ, default 0.500001).
Four-metric penalty is OFF (METRIC_W default 0); same code as ARR_fast_4m.py otherwise.

Fast version of the RG-ARR sampler with VRA and four-metric penalties (Maryland 2012).

Same algorithm as ARR_Phase1_b_parallel_4m.py (error-minimising adaptive randomized rounding, a plan is
written when the error reaches 0), re-implemented with the techniques of the fast MS-ARR code:
  * seed / perturbation matrices are numpy arrays (no dictionaries, no deepcopy per trial)
  * greedy rounding with a heap (same rule as "largest perturbed (node, district) pair on the frontier")
  * population / VRA / four-metric errors vectorised with np.bincount
  * plan identity test with np.array_equal
  * the start nodes of the districts are distinct (a node can no longer start two districts)
  * input dictionaries are built once from the columns (no per-node boolean masks)
  * the process table is written at most every PROC_EVERY seconds, at feasibility and at the time limit

Environment: NCORES, SIMID0, MAX_SECONDS, NITER, OUTDIR, METRIC_W, MAJ (default 0.500001) (see job_4m.slurm).
"""
import os, math, time, heapq, random, datetime
import multiprocessing as mp
import numpy as np
import pandas as pd
import networkx as nx

METRIC_W = float(os.environ.get('METRIC_W', '0'))      # persons per unit of normalised metric violation
MAX_SECONDS = float(os.environ.get('MAX_SECONDS', '1e18'))
NITER = int(os.environ.get('NITER', '150'))
OUT = os.environ.get('OUTDIR', 'result1b_4m')
PROC_EVERY = float(os.environ.get('PROC_EVERY', '30'))
SIMID0 = int(os.environ.get('SIMID0', '1000'))
GT0 = time.time()
LIM_EG, LIM_MM, LIM_DE = 0.08, 0.05, 0.30
EMPTY_VIOLATION = 10.0
PBSMOOTH = int(os.environ.get('PBSMOOTH', '1'))   # 1: continuous partisan-bias penalty; 0: integer |seats - D/2|
PB_SCALE = 0.05

print(datetime.datetime.now(), 'START', flush=True)
lines = pd.read_csv('lines_la.csv')
nodes = pd.read_csv('nodes_la.csv')
assert nodes['NAME'].is_unique
nodeList = list(nodes['NAME'])
N = len(nodeList)
idx = {u: i for i, u in enumerate(nodeList)}
D = len(set(nodes['CD']))
popA = nodes['TOTPOP'].values.astype(float)
bpopA = nodes['BLACK'].values.astype(float)
vD = nodes['CON_D'].values.astype(float)
vR = nodes['CON_R'].values.astype(float)
tol = 0.05
num_majority_black = int(os.environ.get('NMB', '1'))   # number of majority-Black districts required (LA: at least 1)
majority_percent = float(os.environ.get('MAJ', '0.500001'))   # Black share required of the 2 majority-Black districts (i.e. > 0.5)
avg_pop = popA.sum() / D
min_pop, max_pop = avg_pop * (1 - tol), avg_pop * (1 + tol)
G = nx.Graph()
G.add_nodes_from(nodeList)
G.add_edges_from(zip(lines['Source'], lines['Target']))
nbrs = [[idx[w] for w in G.neighbors(u)] for u in nodeList]
ar = np.arange(N)


def round_plan(P, start):
    """Greedy rounding: repeatedly give the frontier pair (v, j) with the largest perturbed value to district j."""
    assign = [-1] * N
    done = [-1] * N                      # -1 unseen, 0 on the frontier, 1 assigned
    heap = []
    push, pop = heapq.heappush, heapq.heappop
    for j, u in enumerate(start):
        assign[u] = j
        done[u] = 1
    for j, u in enumerate(start):
        for v in nbrs[u]:
            if done[v] != 1:
                done[v] = 0
                push(heap, (-P[v][j], v, j))
    while heap:
        _, v, j = pop(heap)
        if done[v] == 1:
            continue
        assign[v] = j
        done[v] = 1
        for w in nbrs[v]:
            if done[w] != 1:
                done[w] = 0
                push(heap, (-P[w][j], w, j))
    return np.array(assign)


def metric_parts(a):
    """Signed metrics (positive = favours Democrats) of a full assignment: EG, MM, partisan-bias seats, declination, D seats.
    Returns None when a district has no votes."""
    m = a >= 0
    aa = a[m]
    d = np.bincount(aa, weights=vD[m], minlength=D)
    r = np.bincount(aa, weights=vR[m], minlength=D)
    t = d + r
    if (t <= 0).any():
        return None
    s = d / t
    T = t.sum()
    wd = np.where(d > r, d - t / 2, d).sum()
    wr = np.where(r > d, r - t / 2, r).sum()
    eg = (wr - wd) / T
    mm = float(np.median(s) - s.mean())
    sh = d.sum() / T
    pb = int(((s + 0.5 - sh) > 0.5).sum())
    W = s > 0.5
    nw, nl = int(W.sum()), int((~W).sum())
    if nl == 0:
        de = -1.0
    elif nw == 0:
        de = 1.0
    else:
        de = 2 / math.pi * (math.atan((1 - 2 * s[~W].mean()) / (nl / D)) - math.atan((2 * s[W].mean() - 1) / (nw / D)))
    k = D // 2
    ss = np.sort(s)[::-1]
    pbgap = max(0.0, sh - ss[k - 1]) + max(0.0, ss[k] - sh)   # 0 iff exactly k districts are above the statewide share (or tie)
    return eg, mm, pb, de, nw, pbgap


def plan_error(a):
    """Population + VRA + metric penalty (all in persons) and the VRA district order."""
    m = a >= 0
    aa = a[m]
    pop_d = np.bincount(aa, weights=popA[m], minlength=D)
    bpop_d = np.bincount(aa, weights=bpopA[m], minlength=D)
    err = float(np.maximum(0.0, np.maximum(min_pop - pop_d, pop_d - max_pop)).sum())
    b_error = pop_d - bpop_d / majority_percent
    b_list = np.argsort(b_error, kind='mergesort')
    err += float(np.maximum(0.0, b_error[b_list[:num_majority_black]]).sum())
    mp_ = metric_parts(a)
    if mp_ is None:
        viol = EMPTY_VIOLATION
    else:
        eg, mm, pb, de, nw, pbgap = mp_
        if pb == D // 2:
            pbv = 0.0
        elif PBSMOOTH:
            pbv = 0.02 + pbgap / PB_SCALE          # smooth: distance of the k-th / (k+1)-th district share from the statewide share
        else:
            pbv = abs(pb - D / 2)
        viol = (max(0, abs(eg) - LIM_EG) / LIM_EG + max(0, abs(mm) - LIM_MM) / LIM_MM
                + pbv + max(0, abs(de) - LIM_DE) / LIM_DE)
    return err + METRIC_W * viol, b_list


def gerry_score(nodes_of_district):
    sub = G.subgraph(nodes_of_district)
    sums = {s: sum(l.values()) for s, l in nx.all_pairs_shortest_path_length(sub)}
    c = min(sums, key=sums.get)
    return sums[c], c


def save_plan(a, b_list, simID):
    b_district = np.zeros(D, int)
    b_district[b_list[:num_majority_black]] = 1
    gs = {}
    for g in range(D):
        members = [nodeList[i] for i in range(N) if a[i] == g]
        gs[g] = (gerry_score(members)[0], len(members), nx.is_connected(G.subgraph(members)))
    pd.DataFrame({'Node': nodeList, 'District': a, 'Black': b_district[a],
                  'avgScore': [gs[g][0] / gs[g][1] for g in a]}).to_csv(
        OUT + '/solution/randomPlan_LA_%s.csv' % simID, index=False)
    pd.DataFrame({'Simulation': simID, 'District': range(D), 'Black': b_district,
                  'Connected': [gs[g][2] for g in range(D)], 'Size': [gs[g][1] for g in range(D)],
                  'Gerry Score': [gs[g][0] for g in range(D)]}).to_csv(
        OUT + '/report/gerryscore_4m_%s.csv' % simID, index=False)


def rmsd(S):
    return math.sqrt(float(((S - 0.5) ** 2).mean()))


def main(core, numCores):
    if hasattr(np.random, 'default_rng') and not os.environ.get('LEGACY_RNG'):
        rand = np.random.default_rng().random
    else:                                   # old numpy (Quest: 1.15): legacy generator, reseeded in every worker process
        np.random.seed()
        rand = np.random.random_sample
    for iteration in range(NITER):
        simID = SIMID0 + core + numCores * iteration
        tic = time.time()
        S = np.full((N, D), 0.5)
        best_assign = None
        best_error = float('inf')
        best_trial = 0
        rows = []
        last_write = 0.0
        nLocal = 0
        trial = 0
        found = False

        def write_process():
            pd.DataFrame(rows, columns=['Core', 'Trial', 'Error', 'Time']).to_csv(
                OUT + '/process/process_4m_%s.csv' % simID, index=False)

        while True:
            if trial % 100 == 0 and time.time() - GT0 > MAX_SECONDS:
                if rows:
                    write_process()
                print('TIMEOUT core', core, 'simID', simID, 'trials', trial, 'best error %.0f' % best_error, flush=True)
                return
            trial += 1
            P = S * rand((N, D))
            start = P.argmax(axis=0).tolist()
            if len(set(start)) < D:          # two districts chose the same node: distinct start nodes in index order
                taken = np.zeros(N, bool)
                start = []
                for j in range(D):
                    u = int(np.where(taken, -1.0, P[:, j]).argmax())
                    taken[u] = True
                    start.append(u)
            a = round_plan(P.tolist(), start)
            err, b_list = plan_error(a)
            same = best_assign is not None and np.array_equal(a, best_assign)
            move = True
            if same:
                nLocal += 1
                if random.random() < min(1, nLocal / 20) * rmsd(S):
                    S.fill(0.5)
                    nLocal = 0
                    move = False
            else:
                nLocal = 0
                if err < best_error:
                    best_error, best_assign, best_trial, best_b = err, a, trial, b_list
                    rows.append([core, trial, err, time.time() - tic])
                    if err < 0.0001:
                        found = True
                        break
                    if time.time() - last_write > PROC_EVERY:
                        write_process()
                        last_write = time.time()
            if move:
                alpha = 1 / (1 + math.exp(4 * rmsd(S)))
                S *= (1 - alpha)
                S[ar, best_assign] += alpha
        write_process()
        save_plan(best_assign, best_b, simID)
        eg, mm, pb, de, nw, _ = metric_parts(best_assign)
        print('FEASIBLE core', core, 'simID', simID, 'trial', best_trial, 'time %.0fs' % (time.time() - tic),
              'EG,MM,PBseats,DE,Dseats =', [round(float(eg), 4), round(float(mm), 4), pb, round(float(de), 4), nw], flush=True)


def main2(arg):
    core, numCores = arg
    try:
        return main(core, numCores)
    except Exception:
        import traceback
        print('CORE FAILED', core, traceback.format_exc(), flush=True)   # one failing core must not stop the others
        return None


if __name__ == '__main__':
    numCores = int(os.environ.get('NCORES', len(os.sched_getaffinity(0))))
    os.makedirs(OUT + '/process', exist_ok=True)
    os.makedirs(OUT + '/report', exist_ok=True)
    os.makedirs(OUT + '/solution', exist_ok=True)
    with mp.Pool(numCores) as p:
        p.map(main2, [(c, numCores) for c in range(numCores)])
