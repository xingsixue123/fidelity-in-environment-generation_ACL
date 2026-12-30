import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math

def _prep(workload):
    keys = {}
    T = []
    for t in workload.txns:
        ops = []
        for (ty, k, pos, L) in t:
            ki = keys.setdefault(k, len(keys))
            ops.append((ty == 'w', ki, pos))
        T.append((tuple(ops), t[0][3] if t else 0))
    return T, len(keys)

def _cost2(T, nk, seq):
    Wt = [-1] * nk; M = [-1] * nk; total = 0; se = 0
    for i in seq:
        ops, L = T[i]
        s = 1
        for w, k, p in ops:
            ks = (M[k] if w else Wt[k]) + 2 - p
            if ks > s: s = ks
        e = s + L - 1
        se += e
        if e > total: total = e
        for w, k, p in ops:
            t = s + p - 1
            if w:
                Wt[k] = t; M[k] = t
            elif t > M[k]:
                M[k] = t
    return total, se

def _sa(T, nk, n, tl, rnd, alpha, init=None):
    cur = list(range(n)) if init is None else init[:]
    if init is None: rnd.shuffle(cur)
    m, se = _cost2(T, nk, cur); f = m + alpha * se / n
    best = (m, cur[:]); t0 = _time.time(); it = 0
    T0 = 3.0; T1 = 0.05; temp = T0
    while True:
        if it % 200 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1: break
            temp = T0 * (T1 / T0) ** el
        it += 1
        i = rnd.randrange(n); j = rnd.randrange(n)
        if i == j: continue
        new = cur[:]
        if rnd.random() < 0.5:
            x = new.pop(i); new.insert(j, x)
        else:
            new[i], new[j] = new[j], new[i]
        m2, se2 = _cost2(T, nk, new); f2 = m2 + alpha * se2 / n
        if f2 <= f or rnd.random() < _math.exp((f - f2) / temp):
            cur = new; f = f2
            if m2 < best[0]: best = (m2, new)
    return best

_BUDGET = {16: 120}

def get_best_schedule(workload, num_seqs):
    rnd = random.Random(12345 + workload.num_txns)
    T, nk = _prep(workload)
    n = workload.num_txns
    L0 = len(workload.txns[0])
    tl = _BUDGET.get(L0, 25)
    m, seq = _sa(T, nk, n, tl, rnd, 0.1)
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
