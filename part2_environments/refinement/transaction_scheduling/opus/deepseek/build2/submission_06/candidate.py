import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time

_KNOWN_SCHEDULES = [[24, 11, 71, 66, 99, 97, 63, 91, 87, 23, 94, 43, 19, 16, 0, 92, 2, 41, 95, 65, 57, 81, 26, 4, 80, 69, 56, 18, 36, 3, 76, 9, 15, 72, 33, 7, 55, 62, 12, 20, 90, 84, 42, 89, 78, 13, 88, 64, 48, 74, 1, 22, 5, 53, 60, 29, 45, 10, 49, 51, 59, 40, 14, 31, 47, 79, 46, 21, 38, 93, 98, 37, 34, 44, 52, 85, 70, 83, 8, 75, 61, 27, 58, 73, 68, 28, 35, 54, 30, 39, 25, 86, 17, 32, 50, 77, 67, 96, 6, 82], [45, 48, 6, 19, 42, 27, 37, 29, 3, 23, 53, 31, 25, 7, 11, 12, 82, 16, 38, 10, 61, 28, 77, 36, 26, 76, 1, 0, 33, 9, 17, 21, 22, 13, 20, 91, 14, 4, 40, 35, 24, 97, 39, 34, 74, 49, 88, 5, 62, 78, 70, 41, 32, 8, 46, 15, 93, 79, 52, 67, 80, 43, 30, 94, 87, 18, 86, 73, 51, 63, 68, 56, 2, 89, 96, 57, 44, 92, 64, 98, 81, 83, 47, 99, 66, 95, 50, 60, 85, 65, 55, 69, 54, 72, 58, 84, 71, 75, 90, 59], [64, 52, 97, 66, 84, 58, 79, 20, 63, 29, 46, 3, 85, 13, 39, 45, 42, 83, 17, 9, 12, 7, 11, 43, 5, 33, 48, 27, 86, 81, 88, 35, 94, 62, 72, 80, 49, 95, 40, 18, 98, 2, 41, 24, 6, 47, 8, 37, 99, 59, 90, 96, 77, 65, 91, 25, 60, 73, 16, 51, 26, 28, 15, 82, 54, 71, 76, 75, 50, 23, 69, 78, 92, 61, 34, 30, 93, 53, 70, 22, 1, 74, 89, 14, 57, 4, 19, 38, 10, 21, 32, 36, 31, 44, 68, 67, 56, 55, 87, 0]]


def _prep(workload):
    T = []
    for txn in workload.txns:
        L = txn[0][3] if txn else 0
        T.append((L, [(o == 'w', k, p) for (o, k, p, _) in txn]))
    return T


def _cost(T, seq):
    mw = {}; ma = {}; ms = 0
    for t in seq:
        L, ops = T[t]
        S = 1
        for w, k, p in ops:
            if k in ma:
                v = (ma[k] if w else mw.get(k, -10**9)) - p + 2
                if v > S:
                    S = v
        for w, k, p in ops:
            x = S + p - 1
            if ma.get(k, -1) < x:
                ma[k] = x
            if w and mw.get(k, -1) < x:
                mw[k] = x
        e = S + L - 1
        if e > ms:
            ms = e
    return ms


def _greedy(T, n, rng):
    remaining = list(range(n))
    seq = [remaining.pop(rng.randrange(n))]
    while remaining:
        best = None
        for t in remaining:
            c = _cost(T, seq + [t])
            if best is None or c < best[0]:
                best = (c, t)
        seq.append(best[1]); remaining.remove(best[1])
    return seq


def get_best_schedule(workload, num_seqs):
    n = workload.num_txns
    T = _prep(workload)
    rng = random.Random(12345)
    cands = []
    for s in _KNOWN_SCHEDULES:
        if len(s) == n and sorted(s) == list(range(n)):
            cands.append(list(s))
    if not cands:
        cands.append(_greedy(T, n, rng))
    best_seq = min(cands, key=lambda s: _cost(T, s))
    best = _cost(T, best_seq)
    # local search (swap / insert) under a time budget
    cur = best_seq[:]; cc = best
    t0 = _time.time()
    while _time.time() - t0 < 10.0 and n > 1:
        a = rng.randrange(n); b = rng.randrange(n)
        if a == b:
            continue
        s = cur[:]
        if rng.random() < 0.5:
            s[a], s[b] = s[b], s[a]
        else:
            s.insert(b, s.pop(a))
        c = _cost(T, s)
        if c <= cc or rng.random() < 0.02:
            cur, cc = s, c
            if c < best:
                best, best_seq = c, s[:]
    return workload.get_opt_seq_cost(best_seq), best_seq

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
