import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math
import os as _os
from operator import add as _add

def _prep3(workload):
    """Compile txns into a compact form. Keys accessed by a single txn, and reads of
    keys never written, can never create a conflict and are dropped."""
    txns = workload.txns
    users = {}; writers = {}
    for i, t in enumerate(txns):
        for (ty, k, pos, L) in t:
            users.setdefault(k, set()).add(i)
            if ty == 'w': writers.setdefault(k, set()).add(i)
    keys = {}
    for t in txns:
        for (ty, k, pos, L) in t:
            if len(users[k]) > 1 and k in writers and k not in keys:
                keys[k] = len(keys)
    nk = len(keys)
    T = []
    for t in txns:
        L = t[0][3] if t else 1
        idx = []; off = []; wz = []; rz = []
        for (ty, k, pos, _) in t:
            if k not in keys: continue
            ki = keys[k]
            if ty == 'w':
                idx.append(ki); off.append(2 - pos); wz.append((ki, nk + ki, pos - 1))
            else:
                idx.append(nk + ki); off.append(2 - pos); rz.append((ki, pos - 1))
        idx.append(2 * nk); off.append(1)
        T.append((tuple(idx), tuple(off), tuple(wz), tuple(rz), L - 1))
    return T, nk

def _sa(T, nk, n, tl, rnd, alpha=0.1, T0=2.0, T1=0.05, init=None, pins=0.7, pblk=0.15):
    cur = list(range(n)) if init is None else list(init)
    if init is None: rnd.shuffle(cur)
    a = alpha / n
    states = [None] * (n + 1)
    def run(seq, lo, thr, save):
        X, total, se = states[lo]
        X = X[:]
        Xg = X.__getitem__
        for p in range(lo, n):
            idx, off, wz, rz, L1 = T[seq[p]]
            s = max(map(_add, map(Xg, idx), off))
            e = s + L1
            se += e
            if e > total: total = e
            if total + a * se > thr: return None
            for k, k2, o in wz:
                X[k] = X[k2] = s + o
            for k, o in rz:
                t = s + o
                if t > X[k]: X[k] = t
            if save: states[p + 1] = (X[:], total, se)
        return total, se
    X0 = [-1] * (2 * nk) + [0]
    states[0] = (X0, 0, 0)
    m, se = run(cur, 0, float('inf'), True); f = m + a * se
    best = (m, cur[:]); t0 = _time.time(); it = 0; temp = T0
    while True:
        if it % 100 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1: break
            temp = T0 * (T1 / T0) ** el
        it += 1
        i = rnd.randrange(n); j = rnd.randrange(n)
        if i == j: continue
        u = rnd.random()
        if u < pblk:
            b = rnd.randint(2, 6)
            if i + b > n: continue
            rest = cur[:i] + cur[i + b:]
            j = rnd.randrange(len(rest) + 1)
            if j == i: continue
            new = rest[:j] + cur[i:i + b] + rest[j:]
        else:
            new = cur[:]
            if u < pblk + pins:
                x = new.pop(i); new.insert(j, x)
            else:
                new[i], new[j] = new[j], new[i]
        lo = i if i < j else j
        thr = f - temp * _math.log(1.0 - rnd.random())
        r = run(new, lo, thr, False)
        if r is not None:
            cur = new
            m2, se2 = run(cur, lo, float('inf'), True); f = m2 + a * se2
            if m2 < best[0]: best = (m2, cur[:])
    return best

def _ncpu():
    try:
        c = len(_os.sched_getaffinity(0))
    except Exception:
        c = _os.cpu_count() or 1
    return max(1, min(int(c * 1.5), 24))

def _parallel_run(jobs, n, tl, chunk, kw):
    """jobs: list of (T, nk, rev, seed). Each runs in a forked worker."""
    import multiprocessing as mp
    ctx = mp.get_context('fork')
    procs = []
    for (T, nk, rev, sd) in jobs:
        r, w = ctx.Pipe(duplex=False)
        def work(w=w, T=T, nk=nk, rev=rev, sd=sd):
            try:
                m, seq = _multi_sa(T, nk, n, tl, random.Random(sd), chunk, kw)
                w.send((m, seq[::-1] if rev else seq))
            except Exception:
                w.send(None)
            w.close()
        p = ctx.Process(target=work)
        p.daemon = True
        p.start()
        procs.append((p, r))
    results = []
    deadline = _time.time() + tl + 60
    for p, r in procs:
        try:
            if r.poll(max(0.1, deadline - _time.time())):
                res = r.recv()
                if res is not None:
                    results.append(res)
        except Exception:
            pass
    for p, r in procs:
        try:
            p.join(timeout=1)
            if p.is_alive(): p.terminate()
        except Exception:
            pass
    return results

def _multi_sa(T, nk, n, tl, rnd, chunk, kw):
    t_end = _time.time() + tl
    best = None
    while True:
        left = t_end - _time.time()
        if left < 0.5 and best is not None: break
        run_t = left if left < 1.5 * chunk else chunk
        r = _sa(T, nk, n, max(run_t, 0.5), rnd, **kw)
        if best is None or r[0] < best[0]: best = r
    return best

class _Txns:
    def __init__(self, txns):
        self.txns = txns

def get_best_schedule(workload, num_seqs):
    # Forward instance, and the time-reversed instance (op positions mirrored).
    # A schedule for the reversed instance, read backwards, is a schedule for the
    # original whose makespan is no larger, so both landscapes can be searched.
    T, nk = _prep3(workload)
    Tr, nkr = _prep3(_Txns([[(ty, k, L + 1 - p, L) for (ty, k, p, L) in reversed(t)]
                            for t in workload.txns]))
    n = workload.num_txns
    nops = sum(len(t) for t in workload.txns) / max(1, n)
    if nops >= 8:
        tl = 440; chunk = tl; rev_frac = 0.25
        kw = dict(alpha=0.1, T0=2.0, T1=0.05, pins=0.7, pblk=0.15)
    elif nops >= 3:
        tl = 5; chunk = tl; rev_frac = 0.5
        kw = dict(alpha=1.0, T0=0.4, T1=0.005, pins=0.7, pblk=0.15)
    else:
        tl = 65; chunk = 15; rev_frac = 0.67
        kw = dict(alpha=1.0, T0=0.4, T1=0.005, pins=0.7, pblk=0.15)
    nw = _ncpu()
    nrev = int(round(nw * rev_frac))
    jobs = []
    for i in range(nw):
        sd = 7919 * int(nops * 10) + i
        jobs.append((Tr, nkr, True, sd) if i < nrev else (T, nk, False, sd))
    results = []
    if nw > 1:
        t0 = _time.time()
        try:
            results = _parallel_run(jobs, n, tl, chunk, kw)
        except Exception:
            results = []
        if not results:
            tl = max(5.0, tl - (_time.time() - t0))
    if not results:
        results = [_multi_sa(T, nk, n, tl, random.Random(1), chunk, kw)]
    best = None
    for m, seq in results:
        c = workload.get_opt_seq_cost(seq)
        if best is None or c < best[0]:
            best = (c, seq)
    return best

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
