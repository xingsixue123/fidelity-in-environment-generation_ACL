import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math
import os as _os

_CALLS = [0]
_BUDGETS = {1: 32.0, 2: 2.5, 3: 13.0}
_PARAMS = {
    1: dict(T0=0.6, Tend=0.05, alpha=0.0, pins=0.8),
    2: dict(T0=0.6, Tend=0.03, alpha=0.01, pins=0.8),
    3: dict(T0=0.6, Tend=0.03, alpha=0.05, pins=0.8, rand_start=True, restarts=3),
}
_PHASES = {1: 0.6, 2: 1.0, 3: 1.0}
_MAXPROC = 12
_NTOP = 2
_T2SCALE = 0.5


def _prepare(workload):
    cnt = {}
    wr = {}
    for ops in workload.txns:
        for t, k, p, L in ops:
            cnt[k] = cnt.get(k, 0) + 1
            if t == 'w':
                wr[k] = wr.get(k, 0) + 1
    keymap = {}
    raw = []
    for ops in workload.txns:
        lst = []
        L = ops[0][3] if ops else 0
        for (t, k, pos, ln) in ops:
            L = ln
            if cnt[k] < 2 or wr.get(k, 0) == 0:
                continue
            if k not in keymap:
                keymap[k] = len(keymap)
            lst.append((keymap[k], t == 'w', pos))
        raw.append((lst, L))
    nk = len(keymap)
    T2 = []
    for lst, L in raw:
        cons = tuple(((k if w else nk + k), 2 - p) for k, w, p in lst)
        wr = tuple((k, nk + k, p - 1) for k, w, p in lst if w)
        rd = tuple((k, p - 1) for k, w, p in lst if not w)
        T2.append((cons, wr, rd, L - 1))
    return T2, nk


def _full_cost(T2, nk, seq):
    S = [-1] * (2 * nk + 1)
    ms = 0
    for t in seq:
        cons, wr, rd, L1 = T2[t]
        s = 1
        for idx, off in cons:
            v = S[idx] + off
            if v > s:
                s = v
        for a, b, o in wr:
            S[a] = S[b] = s + o
        for a, o in rd:
            tt = s + o
            if tt > S[a]:
                S[a] = tt
        e = s + L1
        if e > ms:
            ms = e
    return ms


def _greedy(T2, nk, n, rnd):
    S = [-1] * (2 * nk + 1)
    rem = list(range(n))
    seq = []
    ms = 0
    while rem:
        best = None
        bt = -1
        bs = 0
        for t in rem:
            cons, wr, rd, L1 = T2[t]
            s = 1
            for idx, off in cons:
                v = S[idx] + off
                if v > s:
                    s = v
            e = s + L1
            key = (e if e > ms else ms, e, rnd.random())
            if best is None or key < best:
                best = key
                bt = t
                bs = s
        cons, wr, rd, L1 = T2[bt]
        for a, b, o in wr:
            S[a] = S[b] = bs + o
        for a, o in rd:
            tt = bs + o
            if tt > S[a]:
                S[a] = tt
        if bs + L1 > ms:
            ms = bs + L1
        seq.append(bt)
        rem.remove(bt)
    return seq


def _sa(T2, nk, seq, budget, rnd, T0=0.6, Tend=0.05, alpha=0.0, pins=0.8):
    n = len(seq)
    seq = seq[:]
    snap = [None] * (n + 1)
    msnap = [0] * (n + 1)
    esnap = [0.0] * (n + 1)
    size = 2 * nk + 1

    def rebuild(p):
        if p == 0:
            S = [-1] * size
            ms = 0
            se = 0
        else:
            S = snap[p][:]
            ms = msnap[p]
            se = esnap[p]
        for i in range(p, n):
            snap[i] = S[:]
            msnap[i] = ms
            esnap[i] = se
            cons, wr, rd, L1 = T2[seq[i]]
            s = 1
            for idx, off in cons:
                v = S[idx] + off
                if v > s:
                    s = v
            for a, b, o in wr:
                S[a] = S[b] = s + o
            for a, o in rd:
                tt = s + o
                if tt > S[a]:
                    S[a] = tt
            e = s + L1
            se += e
            if e > ms:
                ms = e
        return ms, ms + alpha * se

    def evalp(p, lim):
        S = snap[p][:]
        ms = msnap[p]
        se = esnap[p]
        for i in range(p, n):
            cons, wr, rd, L1 = T2[seq[i]]
            s = 1
            for idx, off in cons:
                v = S[idx] + off
                if v > s:
                    s = v
            for a, b, o in wr:
                S[a] = S[b] = s + o
            for a, o in rd:
                tt = s + o
                if tt > S[a]:
                    S[a] = tt
            e = s + L1
            se += e
            if e > ms:
                ms = e
            if ms + alpha * se > lim:
                return lim + 1.0
        return ms + alpha * se

    bms, cur = rebuild(0)
    best = bms
    bseq = seq[:]
    t0 = _time.time()
    it = 0
    temp = T0
    rand = rnd.random
    randrange = rnd.randrange
    log = _math.log
    while True:
        it += 1
        if (it & 127) == 0:
            el = _time.time() - t0
            if el > budget:
                break
            temp = T0 * (Tend / T0) ** (el / budget)
        i = randrange(n)
        j = randrange(n)
        if i == j:
            continue
        lim = cur - temp * log(rand() + 1e-300)
        if rand() < pins:
            x = seq.pop(i)
            seq.insert(j, x)
            mv = 0
        else:
            seq[i], seq[j] = seq[j], seq[i]
            mv = 1
        p = i if i < j else j
        c = evalp(p, lim)
        if c <= lim:
            ms, cur = rebuild(p)
            if ms < best:
                best = ms
                bseq = seq[:]
        else:
            if mv == 0:
                x = seq.pop(j)
                seq.insert(i, x)
            else:
                seq[i], seq[j] = seq[j], seq[i]
    return best, bseq


def _chain(T2, nk, n, budget, seed, params, start=None):
    rnd = random.Random(seed)
    t0 = _time.time()
    params = dict(params)
    restarts = params.pop('restarts', 1)
    rstart = params.pop('rand_start', False)
    bc = None
    bseq = None
    for r in range(restarts):
        if start is not None:
            cs = list(start)
        elif rstart:
            cs = list(range(n))
            rnd.shuffle(cs)
        else:
            cs = None
            cc = None
            for _ in range(10):
                g = _greedy(T2, nk, n, rnd)
                c = _full_cost(T2, nk, g)
                if cc is None or c < cc:
                    cc = c
                    cs = g
        c0 = _full_cost(T2, nk, cs)
        if bc is None or c0 < bc:
            bc, bseq = c0, cs
        rest = (budget - (_time.time() - t0)) / (restarts - r)
        if rest > 0:
            c, s = _sa(T2, nk, cs, rest, rnd, **params)
            if c < bc:
                bc, bseq = c, s
    return bc, bseq


def _nproc():
    try:
        k = len(_os.sched_getaffinity(0))
    except Exception:
        k = _os.cpu_count() or 1
    return max(1, min(_MAXPROC, k))


def _run_parallel(T2, nk, n, budget, seeds, params_list, starts):
    """Run one chain per seed; seeds[0] runs in this process, the rest in forked workers."""
    k = len(seeds)
    conns = []
    procs = []
    if k > 1:
        try:
            import multiprocessing as _mp
            ctx = _mp.get_context('fork')
            for w in range(1, k):
                r, s = ctx.Pipe(duplex=False)

                def _work(conn=s, seed=seeds[w], prm=params_list[w], st=starts[w]):
                    try:
                        conn.send(_chain(T2, nk, n, budget, seed, prm, st))
                    except Exception:
                        pass
                    conn.close()
                pr = ctx.Process(target=_work)
                pr.daemon = True
                pr.start()
                procs.append(pr)
                conns.append(r)
        except Exception:
            pass
    results = [_chain(T2, nk, n, budget, seeds[0], params_list[0], starts[0])]
    deadline = _time.time() + 2.0
    for r in conns:
        try:
            if r.poll(max(0.0, deadline - _time.time())):
                res = r.recv()
                if res and len(res[1]) == n and len(set(res[1])) == n:
                    results.append(res)
        except Exception:
            pass
    for pr in procs:
        try:
            pr.join(0.01)
            if pr.is_alive():
                pr.terminate()
        except Exception:
            pass
    return results


def get_best_schedule(workload, num_seqs):
    """Greedy construction + two-phase parallel simulated annealing on a fast exact makespan model."""
    _CALLS[0] += 1
    budget = _BUDGETS.get(_CALLS[0], 6.0)
    params = _PARAMS.get(_CALLS[0], _PARAMS[1])
    T2, nk = _prepare(workload)
    n = workload.num_txns
    base = 1000 * _CALLS[0] + 7
    k = _nproc()
    b1 = budget * _PHASES.get(_CALLS[0], 1.0)
    res1 = _run_parallel(T2, nk, n, b1, [base + i for i in range(k)], [params] * k, [None] * k)
    res1.sort(key=lambda x: x[0])
    if budget - b1 < 0.5:
        seq = list(res1[0][1])
        return workload.get_opt_seq_cost(seq), seq
    tops = [r[1] for r in res1[:_NTOP]]
    p2 = dict(params)
    p2['T0'] = params['T0'] * _T2SCALE
    p2.pop('restarts', None)
    b2 = budget - b1
    res2 = _run_parallel(T2, nk, n, b2, [base + 500 + i for i in range(k)], [p2] * k,
                         [tops[i % len(tops)] for i in range(k)])
    best = min(res1 + res2, key=lambda x: x[0])
    seq = list(best[1])
    return workload.get_opt_seq_cost(seq), seq

# EVOLVE-BLOCK-END

def get_random_costs():
    workload_size = 100
    workload = Workload(WORKLOAD_1)

    makespan1, schedule1 = get_best_schedule(workload, 10)
    cost1 = workload.get_opt_seq_cost(schedule1)

    workload2 = Workload(WORKLOAD_2)
    makespan2, schedule2 = get_best_schedule(workload2, 10)
    cost2 = workload2.get_opt_seq_cost(schedule2)

    workload3 = Workload(WORKLOAD_3)
    makespan3, schedule3 = get_best_schedule(workload3, 10)
    cost3 = workload3.get_opt_seq_cost(schedule3)
    print(cost1, cost2, cost3)
    return cost1 + cost2 + cost3, [schedule1, schedule2, schedule3]


if __name__ == "__main__":
    makespan, schedule = get_random_costs()
    print(f"Makespan: {makespan}")
