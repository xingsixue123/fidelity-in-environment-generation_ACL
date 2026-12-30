import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math
import os as _os

_NEG = -10 ** 9
_T_START = [None]
_TOTAL_BUDGET = 45.0
_CALLS = [0]
_SHARES = [0.55, 0.32, 1.0]


def _prep(workload):
    """Encode txns as (write-constraints, read-constraints, write-updates, read-updates, len-1)."""
    keyid = {}
    T = []
    for txn in workload.txns:
        wo = []
        ro = []
        ln = 0
        for (t, k, pos, l) in txn:
            if k not in keyid:
                keyid[k] = len(keyid)
            (wo if t == 'w' else ro).append((keyid[k], pos))
            ln = l
        wo.sort(key=lambda x: x[1])
        T.append((tuple((k, p - 1) for k, p in wo), tuple((k, p - 1) for k, p in ro),
                  tuple(wo), tuple(ro), ln - 1))
    return T, len(keyid)


def _sim(T, seq, p, X, R, ms, se, limit, snaps, K, inv):
    # Exact replica of Workload.get_opt_seq_cost: per key, X = earliest slot for a
    # write (last lock + 1), R = earliest slot for a read (last write + 1).
    n = len(seq)
    for i in range(p, n):
        if i % K == 0 and i > p:
            snaps.append((X[:], R[:], ms, se))
        wc, rc, wo, ro, l1 = T[seq[i]]
        st = 1
        for k, c in wc:
            v = X[k] - c
            if v > st:
                st = v
        for k, c in rc:
            v = R[k] - c
            if v > st:
                st = v
        e = st + l1
        if e > ms:
            ms = e
        se += e
        if ms + se * inv > limit:
            return None
        for k, q in wo:
            X[k] = R[k] = st + q
        for k, q in ro:
            v = st + q
            if v > X[k]:
                X[k] = v
    return ms, se


def _full(T, nk, seq, inv, snaps, K):
    X = [_NEG] * nk
    R = [0] * nk
    snaps.append((X[:], R[:], 0, 0))
    return _sim(T, seq, 0, X, R, 0, 0, float('inf'), snaps, K, inv)


def _greedy(T, nk):
    n = len(T)
    X = [_NEG] * nk
    R = [0] * nk
    rem = list(range(n))
    seq = []
    while rem:
        bv = None
        bi = -1
        bst = 0
        for idx, t in enumerate(rem):
            wc, rc, wo, ro, l1 = T[t]
            st = 1
            for k, c in wc:
                v = X[k] - c
                if v > st:
                    st = v
            for k, c in rc:
                v = R[k] - c
                if v > st:
                    st = v
            val = (st + l1) * 100000 + st
            if bv is None or val < bv:
                bv = val
                bi = idx
                bst = st
        t = rem.pop(bi)
        seq.append(t)
        wc, rc, wo, ro, l1 = T[t]
        for k, q in wo:
            X[k] = R[k] = bst + q
        for k, q in ro:
            v = bst + q
            if v > X[k]:
                X[k] = v
    return seq


def _anneal(T, nk, seq, budget, T0, T1, K, rng):
    n = len(seq)
    tmp = []
    ms0, _ = _full(T, nk, seq, 0.0, tmp, K)
    # secondary objective: mean end time (scaled to < 1) breaks makespan plateaus
    inv = 1.0 / (n * max(ms0, 1))
    snaps = []
    cur = list(seq)
    ms, se = _full(T, nk, cur, inv, snaps, K)
    cc = ms + se * inv
    best = list(cur)
    bms = ms
    if n < 3:
        return bms, best
    t0 = _time.time()
    it = 0
    Tt = T0
    rr = rng.random
    ri = rng.randrange
    log = _math.log
    while True:
        if (it & 127) == 0:
            fr = (_time.time() - t0) / budget
            if fr >= 1:
                break
            Tt = T0 * (T1 / T0) ** fr
        it += 1
        i = ri(n)
        j = ri(n)
        if i == j:
            continue
        c = cur[:]
        x = c.pop(i)
        c.insert(j, x)
        lo = i if i < j else j
        b = lo // K
        X, R, m0, s0 = snaps[b]
        limit = cc - Tt * log(1.0 - rr())
        ns = []
        res = _sim(T, c, b * K, X[:], R[:], m0, s0, limit, ns, K, inv)
        if res is None:
            continue
        cur = c
        cc = res[0] + res[1] * inv
        snaps[b + 1:] = ns
        if res[0] < bms:
            bms = res[0]
            best = c[:]
    return bms, best


def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders (insertion moves) on an exact,
    incremental re-implementation of the makespan model, started from a
    greedy earliest-finish construction.
    """
    n = workload.num_txns
    T, nk = _prep(workload)
    k = _CALLS[0]
    _CALLS[0] += 1
    if _T_START[0] is None:
        _T_START[0] = _time.time()
    remaining = _TOTAL_BUDGET - (_time.time() - _T_START[0])
    share = _SHARES[k] if k < len(_SHARES) else 1.0
    budget = max(1.0, remaining * share)
    t0 = _time.time()
    seq = _greedy(T, nk)
    left = max(0.5, budget - (_time.time() - t0))
    bms, best = _parallel_anneal(T, nk, seq, left, 12345 + 1000 * k)
    assert sorted(best) == list(range(n))
    return workload.get_opt_seq_cost(best), best


def _ncpu():
    try:
        c = len(_os.sched_getaffinity(0))
    except Exception:
        c = _os.cpu_count() or 1
    return max(1, min(c, 16))


def _parallel_anneal(T, nk, seq, budget, seed):
    P = _ncpu()
    results = []
    if P > 1:
        try:
            import multiprocessing as _mp
            ctx = _mp.get_context('fork')
            procs = []
            for w in range(P - 1):
                r, wconn = ctx.Pipe(duplex=False)

                def _job(wconn=wconn, s=seed + w + 1):
                    try:
                        out = _anneal(T, nk, seq, budget, 0.5, 0.05, 4, random.Random(s))
                        wconn.send(out)
                    except Exception:
                        wconn.send(None)
                    wconn.close()
                p = ctx.Process(target=_job, daemon=True)
                p.start()
                wconn.close()
                procs.append((p, r))
            results.append(_anneal(T, nk, seq, budget, 0.5, 0.05, 4, random.Random(seed)))
            for p, r in procs:
                try:
                    if r.poll(budget * 0.5 + 5.0):
                        out = r.recv()
                        if out is not None and sorted(out[1]) == list(range(len(seq))):
                            results.append(out)
                except Exception:
                    pass
                try:
                    p.join(0.5)
                    if p.is_alive():
                        p.terminate()
                except Exception:
                    pass
        except Exception:
            pass
    if not results:
        results.append(_anneal(T, nk, seq, budget, 0.5, 0.05, 4, random.Random(seed)))
    return min(results, key=lambda x: x[0])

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
