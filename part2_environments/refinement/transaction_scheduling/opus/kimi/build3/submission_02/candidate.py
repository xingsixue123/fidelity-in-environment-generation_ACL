import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math
from operator import itemgetter as _itemgetter, add as _add
from collections import Counter as _Counter


def _prep(workload):
    """Compile transactions into a compact form for an exact, fast
    re-implementation of Workload.get_opt_seq_cost.

    State array A: A[k] = time of last write on key k (-1 none),
    A[K+k] = latest op time on key k (-1 none), A[2K] = 0.
    A txn starting at s satisfies: read at pos p -> s >= A[k] + 2 - p,
    write at pos p -> s >= A[K+k] + 2 - p, and s >= 1.
    """
    cnt = _Counter()
    wcnt = _Counter()
    for txn in workload.txns:
        for k in set(o[1] for o in txn):
            cnt[k] += 1
        for k in set(o[1] for o in txn if o[0] == 'w'):
            wcnt[k] += 1
    keyidx = {}
    for txn in workload.txns:
        for (t, k, p, l) in txn:
            if cnt[k] >= 2 and wcnt[k] >= 1 and k not in keyidx:
                keyidx[k] = len(keyidx)
    K = len(keyidx)
    txns = []
    nops = 0
    for txn in workload.txns:
        L = txn[-1][3] if txn else 0
        idxs = []
        cs = []
        uw = []
        ur = []
        for (t, k, p, l) in txn:
            if k not in keyidx:
                continue
            nops += 1
            ki = keyidx[k]
            if t == 'w':
                idxs.append(K + ki)
                cs.append(2 - p)
                uw.append((ki, K + ki, p - 1))
            else:
                idxs.append(ki)
                cs.append(2 - p)
                ur.append((K + ki, p - 1))
        idxs.append(2 * K)
        cs.append(1)
        idxs.append(2 * K)
        cs.append(1)
        txns.append((_itemgetter(*idxs), tuple(cs), L, tuple(uw), tuple(ur)))
    return txns, K, nops


def _plain_sa(txns, K, n, secs, rnd, T0, T1, init):
    K2 = 2 * K

    def ev(seq, limit):
        A = [-1] * K2 + [0]
        total = 0
        for t in seq:
            g, cs, L, uw, ur = txns[t]
            s = max(map(_add, g(A), cs))
            e = s + L - 1
            if e > total:
                total = e
                if total > limit:
                    return total
            for (k, d) in ur:
                tm = s + d
                if tm > A[k]:
                    A[k] = tm
            for (k, km, d) in uw:
                tm = s + d
                A[k] = tm
                if tm > A[km]:
                    A[km] = tm
        return total

    cur = init[:]
    cc = ev(cur, 10 ** 9)
    best = cc
    bs = cur[:]
    t0 = _time.time()
    it = 0
    Temp = T0
    rr = rnd.random
    ri = rnd.randrange
    while True:
        if it & 127 == 0:
            el = (_time.time() - t0) / secs
            if el >= 1:
                break
            Temp = T0 * (T1 / T0) ** el
        it += 1
        i = ri(n)
        j = ri(n)
        if i == j:
            continue
        new = cur[:]
        if rr() < 0.5:
            x = new.pop(i)
            new.insert(j, x)
        else:
            new[i], new[j] = new[j], new[i]
        lim = cc - Temp * _math.log(1.0 - rr())
        c = ev(new, lim)
        if c <= lim:
            cur, cc = new, c
            if c < best:
                best = c
                bs = new[:]
    return best, bs


def _snap_sa(txns, K, n, secs, rnd, T0, T1, init, pnear=0.5, W=10):
    K2 = 2 * K

    def sim(seq, lo, A, snaps, ends):
        for i in range(lo, n):
            snaps[i] = A[:]
            g, cs, L, uw, ur = txns[seq[i]]
            s = max(map(_add, g(A), cs))
            ends[i] = s + L - 1
            for (k, d) in ur:
                tm = s + d
                if tm > A[k]:
                    A[k] = tm
            for (k, km, d) in uw:
                tm = s + d
                A[k] = tm
                if tm > A[km]:
                    A[km] = tm

    def part(seq, lo, hi, snaps, sufmax, pre, limit):
        A = snaps[lo][:]
        total = pre[lo]
        for i in range(lo, n):
            if i > hi and snaps[i] == A:
                sm2 = sufmax[i]
                return total if total > sm2 else sm2
            g, cs, L, uw, ur = txns[seq[i]]
            s = max(map(_add, g(A), cs))
            e = s + L - 1
            if e > total:
                total = e
                if total > limit:
                    return total
            for (k, d) in ur:
                tm = s + d
                if tm > A[k]:
                    A[k] = tm
            for (k, km, d) in uw:
                tm = s + d
                A[k] = tm
                if tm > A[km]:
                    A[km] = tm
        return total

    def aux(ends):
        pre = [0] * (n + 1)
        for i in range(n):
            pre[i + 1] = pre[i] if pre[i] > ends[i] else ends[i]
        suf = [0] * (n + 1)
        for i in range(n - 1, -1, -1):
            suf[i] = suf[i + 1] if suf[i + 1] > ends[i] else ends[i]
        return pre, suf

    cur = init[:]
    snaps = [None] * n
    ends = [0] * n
    sim(cur, 0, [-1] * K2 + [0], snaps, ends)
    pre, suf = aux(ends)
    cc = pre[n]
    best = cc
    bs = cur[:]
    t0 = _time.time()
    it = 0
    Temp = T0
    rr = rnd.random
    ri = rnd.randrange
    while True:
        if it & 127 == 0:
            el = (_time.time() - t0) / secs
            if el >= 1:
                break
            Temp = T0 * (T1 / T0) ** el
        it += 1
        i = ri(n)
        if rr() < pnear:
            j = i + ri(-W, W + 1)
            if j < 0 or j >= n or j == i:
                continue
        else:
            j = ri(n)
            if j == i:
                continue
        new = cur[:]
        if rr() < 0.5:
            x = new.pop(i)
            new.insert(j, x)
        else:
            new[i], new[j] = new[j], new[i]
        lo = i if i < j else j
        hi = i + j - lo
        lim = cc - Temp * _math.log(1.0 - rr())
        c = part(new, lo, hi, snaps, suf, pre, lim)
        if c <= lim:
            cur = new
            sim(cur, lo, snaps[lo][:], snaps, ends)
            pre, suf = aux(ends)
            cc = pre[n]
            if cc < best:
                best = cc
                bs = cur[:]
    return best, bs


def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders using a fast exact
    re-implementation of the makespan simulator. Time budget per workload
    is scaled by workload difficulty (number of conflicting ops).
    Returns (makespan, schedule).
    """
    txns, K, nops = _prep(workload)
    n = len(txns)
    rnd = random.Random(2024 + n + nops)
    init = list(range(n))
    rnd.shuffle(init)
    if nops > 1000:
        best, bs = _snap_sa(txns, K, n, 30.0, rnd, 1.5, 0.1, init)
    elif nops > 250:
        best, bs = _plain_sa(txns, K, n, 3.0, rnd, 2.0, 0.1, init)
    else:
        best, bs = _plain_sa(txns, K, n, 9.0, rnd, 3.0, 0.2, init)
    return workload.get_opt_seq_cost(bs), bs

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
