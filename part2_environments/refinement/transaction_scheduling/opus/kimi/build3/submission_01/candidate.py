import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math

def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders, using a fast exact
    re-implementation of Workload.get_opt_seq_cost.
    Returns (makespan, schedule).
    """
    TIME_BUDGET = 12.0
    keyidx = {}
    T = []
    lens = []
    for txn in workload.txns:
        ops = []
        L = 0
        for (t, k, p, l) in txn:
            if k not in keyidx:
                keyidx[k] = len(keyidx)
            ops.append((keyidx[k], p, t == 'w'))
            L = l
        T.append(ops)
        lens.append(L)
    K = len(keyidx)
    n = workload.num_txns

    def ev(seq):
        lw = [-1] * K
        ma = [-1] * K
        total = 0
        for t in seq:
            ops = T[t]
            s = 1
            for (k, p, w) in ops:
                m = ma[k]
                if m >= 0:
                    if w or lw[k] == m:
                        v = m + 2 - p
                    else:
                        l = lw[k]
                        v = l + 2 - p if l >= 0 else 1 - p
                    if v > s:
                        s = v
            e = s + lens[t] - 1
            if e > total:
                total = e
            for (k, p, w) in ops:
                tm = s + p - 1
                if w:
                    lw[k] = tm
                if tm > ma[k]:
                    ma[k] = tm
        return total

    rnd = random.Random(12345)
    cur = list(range(n))
    rnd.shuffle(cur)
    cc = ev(cur)
    best = cc
    bs = cur[:]
    t0 = _time.time()
    it = 0
    T0, T1 = 3.0, 0.2
    Temp = T0
    while True:
        if it % 200 == 0:
            el = (_time.time() - t0) / TIME_BUDGET
            if el >= 1:
                break
            Temp = T0 * (T1 / T0) ** el
        it += 1
        i = rnd.randrange(n)
        j = rnd.randrange(n)
        if i == j:
            continue
        new = cur[:]
        if rnd.random() < 0.5:
            x = new.pop(i)
            new.insert(j, x)
        else:
            new[i], new[j] = new[j], new[i]
        c = ev(new)
        if c <= cc or rnd.random() < _math.exp((cc - c) / Temp):
            cur, cc = new, c
            if c < best:
                best = c
                bs = new[:]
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
