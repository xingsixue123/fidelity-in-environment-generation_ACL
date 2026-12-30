import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math

_BUDGETS = {0: 37.0, 1: 3.0, 2: 9.0}
_TEMPS = {0: 2.0, 1: 2.0, 2: 1.0}
_CALLS = [0]


def _prep(workload):
    from collections import defaultdict
    tx = defaultdict(set)
    nw = defaultdict(int)
    for i, t in enumerate(workload.txns):
        for (o, k, p, l) in t:
            tx[k].add(i)
            if o == "w":
                nw[k] += 1
    keyid = {}
    WR, RD, LENS = [], [], []
    for t in workload.txns:
        L = 0
        wr, rd = [], []
        for (o, k, p, l) in t:
            L = l
            if len(tx[k]) > 1 and nw[k] > 0:
                if k not in keyid:
                    keyid[k] = len(keyid)
                if o == "w":
                    wr.append((keyid[k], 2 - p, p - 1))
                else:
                    rd.append((keyid[k], 2 - p, p - 1))
        WR.append(tuple(wr))
        RD.append(tuple(rd))
        LENS.append(L)
    return WR, RD, LENS, max(1, len(keyid))


def _run(WR, RD, LENS, seq, a, LW, MT, ms, sm, alpha, thr, snaps):
    LW = LW[:]
    MT = MT[:]
    n = len(seq)
    for idx in range(a, n):
        if snaps is not None:
            snaps[idx] = (LW[:], MT[:], ms, sm)
        x = seq[idx]
        wr = WR[x]
        rd = RD[x]
        s = 1
        for (k, c, d) in wr:
            v = MT[k] + c
            if v > s:
                s = v
        for (k, c, d) in rd:
            v = LW[k] + c
            if v > s:
                s = v
        for (k, c, d) in wr:
            LW[k] = MT[k] = s + d
        for (k, c, d) in rd:
            tt = s + d
            if tt > MT[k]:
                MT[k] = tt
        e = s + LENS[x] - 1
        sm += e
        if e > ms:
            ms = e
        if ms + alpha * sm > thr:
            return ms + alpha * sm, ms
    return ms + alpha * sm, ms


def _greedy(WR, RD, LENS, nk, rng, crit, noise):
    n = len(WR)
    rem = list(range(n))
    seq = []
    LW = [-1] * nk
    MT = [-10 ** 9] * nk
    ms = 0
    while rem:
        bk = None
        best = None
        for x in rem:
            s = 1
            for (k, c, d) in WR[x]:
                v = MT[k] + c
                if v > s:
                    s = v
            for (k, c, d) in RD[x]:
                v = LW[k] + c
                if v > s:
                    s = v
            e = s + LENS[x] - 1
            if crit == 0:
                key = (max(ms, e), rng.random())
            elif crit == 1:
                key = (s + noise * rng.random(), -LENS[x])
            else:
                key = (max(ms, e), s + noise * rng.random())
            if bk is None or key < bk:
                bk = key
                best = x
        x = best
        s = 1
        for (k, c, d) in WR[x]:
            v = MT[k] + c
            if v > s:
                s = v
        for (k, c, d) in RD[x]:
            v = LW[k] + c
            if v > s:
                s = v
        for (k, c, d) in WR[x]:
            LW[k] = MT[k] = s + d
        for (k, c, d) in RD[x]:
            tt = s + d
            if tt > MT[k]:
                MT[k] = tt
        e = s + LENS[x] - 1
        if e > ms:
            ms = e
        seq.append(x)
        rem.remove(x)
    return ms, seq


def _anneal(WR, RD, LENS, nk, seq, T0, T1, tl, rng, alpha):
    n = len(seq)
    snaps = [None] * n
    LW0 = [-1] * nk
    MT0 = [-10 ** 9] * nk
    cur, cms = _run(WR, RD, LENS, seq, 0, LW0, MT0, 0, 0, alpha, 1e18, snaps)
    best = cms
    bs = seq[:]
    rnd = rng.random
    rr = rng.randrange
    log = _math.log
    t0 = _time.time()
    it = 0
    T = T0
    while True:
        if it & 63 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1:
                break
            T = T0 * (T1 / T0) ** el
        it += 1
        i = rr(n)
        j = rr(n)
        if i == j:
            continue
        s2 = seq[:]
        if rnd() < 0.8:
            x = s2.pop(i)
            s2.insert(j, x)
        else:
            s2[i], s2[j] = s2[j], s2[i]
        a = i if i < j else j
        thr = cur - T * log(rnd() + 1e-300)
        LW, MT, ms, sm = snaps[a]
        c, cm = _run(WR, RD, LENS, s2, a, LW, MT, ms, sm, alpha, thr, None)
        if c <= thr:
            seq = s2
            cur = c
            _run(WR, RD, LENS, seq, a, LW, MT, ms, sm, alpha, 1e18, snaps)
            if cm < best:
                best = cm
                bs = s2[:]
    return best, bs



def _chain(WR, RD, LENS, nk, seed, tl, T0, T1, alpha):
    import random as _random
    rng = _random.Random(seed)
    tstart = _time.time()
    best_ms, best_seq = None, None
    for crit, noise in [(1, 0.0), (0, 0.0), (2, 1.0), (1, 1.0)]:
        ms, sq = _greedy(WR, RD, LENS, nk, rng, crit, noise)
        if best_ms is None or ms < best_ms:
            best_ms, best_seq = ms, sq
    remaining = tl - (_time.time() - tstart)
    if remaining > 0.2:
        ms, sq = _anneal(WR, RD, LENS, nk, best_seq[:], T0, T1, remaining, rng, alpha)
        if ms < best_ms:
            best_ms, best_seq = ms, sq
    return best_ms, best_seq


def _child(conn, args):
    try:
        conn.send(_chain(*args))
    except BaseException:
        pass
    finally:
        try:
            conn.close()
        except BaseException:
            pass
        import os as _os
        _os._exit(0)


def _ncpu():
    import os as _os
    try:
        n = len(_os.sched_getaffinity(0))
    except Exception:
        n = _os.cpu_count() or 1
    return max(1, min(2, n))


def get_best_schedule(workload, num_seqs):
    """
    Greedy construction followed by simulated annealing (insert/swap moves)
    using an exact, incremental re-implementation of the makespan simulator.
    Several independent annealing chains run in parallel (forked processes)
    when multiple CPUs are available; the best schedule is returned.
    """
    call = _CALLS[0]
    _CALLS[0] += 1
    budget = _BUDGETS.get(call, 5.0)
    WR, RD, LENS, nk = _prep(workload)
    n = len(WR)
    if n <= 1:
        seq = list(range(n))
        return workload.get_opt_seq_cost(seq), seq
    T0, T1, alpha = _TEMPS.get(call, 2.0), 0.05, 0.02
    k = _ncpu()
    procs = []
    if k > 1:
        try:
            import multiprocessing as _mp
            ctx = _mp.get_context("fork")
            for c in range(1, k):
                r, w = ctx.Pipe(False)
                p = ctx.Process(target=_child, args=(w, (WR, RD, LENS, nk, 1000 * call + c, budget, T0, T1, alpha)))
                p.daemon = True
                p.start()
                w.close()
                procs.append((p, r))
        except Exception:
            pass
    tstart = _time.time()
    best_ms, best_seq = _chain(WR, RD, LENS, nk, 1000 * call, budget, T0, T1, alpha)
    for p, r in procs:
        try:
            left = max(0.05, budget + 2.0 - (_time.time() - tstart))
            if r.poll(left):
                ms, sq = r.recv()
                if len(sq) == n and len(set(sq)) == n and ms < best_ms:
                    best_ms, best_seq = ms, sq
        except Exception:
            pass
        try:
            p.join(0.2)
            if p.is_alive():
                p.terminate()
        except Exception:
            pass
    cost = workload.get_opt_seq_cost(best_seq)
    return cost, best_seq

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
