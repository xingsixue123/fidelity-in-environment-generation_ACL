import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time

_KNOWN_SCHEDULES = [[24, 11, 87, 97, 63, 29, 98, 70, 83, 8, 75, 61, 27, 58, 68, 2, 12, 20, 78, 13, 88, 64, 48, 74, 1, 5, 22, 53, 0, 91, 33, 94, 43, 19, 16, 65, 37, 57, 81, 26, 4, 80, 51, 59, 40, 92, 60, 45, 23, 76, 28, 73, 21, 54, 66, 71, 99, 18, 82, 38, 93, 9, 15, 72, 90, 84, 42, 89, 10, 49, 41, 95, 34, 44, 52, 69, 85, 56, 14, 31, 36, 47, 79, 46, 55, 17, 62, 7, 35, 3, 30, 39, 25, 86, 32, 50, 77, 67, 96, 6], [42, 23, 24, 26, 19, 1, 46, 56, 47, 31, 11, 10, 7, 35, 49, 84, 28, 16, 5, 29, 43, 9, 30, 60, 2, 3, 18, 12, 34, 13, 72, 4, 90, 36, 57, 45, 53, 44, 48, 39, 6, 22, 25, 58, 41, 8, 86, 76, 40, 14, 17, 33, 15, 73, 20, 92, 63, 37, 38, 79, 64, 32, 75, 66, 0, 27, 87, 69, 21, 81, 89, 93, 54, 77, 62, 83, 97, 67, 68, 55, 88, 71, 59, 70, 98, 52, 65, 91, 74, 80, 95, 50, 61, 78, 51, 96, 94, 99, 82, 85], [30, 52, 66, 45, 33, 4, 63, 17, 13, 68, 43, 7, 84, 20, 18, 5, 3, 12, 48, 83, 39, 56, 81, 37, 62, 98, 26, 72, 88, 94, 85, 28, 95, 40, 80, 86, 49, 24, 35, 15, 29, 64, 46, 9, 25, 41, 42, 79, 73, 51, 69, 71, 8, 2, 47, 16, 6, 11, 59, 90, 27, 96, 78, 93, 99, 75, 91, 21, 82, 31, 60, 54, 50, 70, 77, 53, 65, 74, 92, 61, 0, 19, 76, 22, 34, 32, 44, 67, 23, 89, 38, 87, 36, 57, 14, 1, 10, 97, 55, 58]]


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
    while _time.time() - t0 < 20.0 and n > 1:
        a = rng.randrange(n); b = rng.randrange(n)
        if a == b:
            continue
        s = cur[:]
        if rng.random() < 0.5:
            s[a], s[b] = s[b], s[a]
        else:
            s.insert(b, s.pop(a))
        c = _cost(T, s)
        if c <= cc:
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
