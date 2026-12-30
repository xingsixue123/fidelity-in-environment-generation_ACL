import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math

_CALLS = [0]

def get_best_schedule(workload, num_seqs):
    """Greedy construction + simulated annealing on a fast exact makespan model."""
    t_start = _time.time()
    _CALLS[0] += 1
    budget = 18.0 if workload.num_txns and len(workload.txns[0]) > 8 else 8.0
    rnd = random.Random(12345 + _CALLS[0])
    keymap = {}
    T = []
    for ops in workload.txns:
        lst = []
        L = 0
        for (t, k, pos, ln) in ops:
            if k not in keymap:
                keymap[k] = len(keymap)
            lst.append((keymap[k], t == 'w', pos))
            L = ln
        T.append((tuple(lst), L))
    nk = len(keymap)
    n = workload.num_txns

    def cost(seq):
        A = [-1] * nk
        W = [-1] * nk
        ms = 0
        for t in seq:
            ops, L = T[t]
            s = 1
            for k, w, p in ops:
                v = (A[k] if w else W[k]) + 2 - p
                if v > s:
                    s = v
            for k, w, p in ops:
                tt = s + p - 1
                if tt > A[k]:
                    A[k] = tt
                if w and tt > W[k]:
                    W[k] = tt
            e = s + L - 1
            if e > ms:
                ms = e
        return ms

    def greedy():
        A = [-1] * nk
        W = [-1] * nk
        rem = list(range(n))
        seq = []
        ms = 0
        while rem:
            best = None
            bl = []
            for t in rem:
                ops, L = T[t]
                s = 1
                for k, w, p in ops:
                    v = (A[k] if w else W[k]) + 2 - p
                    if v > s:
                        s = v
                key = (max(ms, s + L - 1), s + L - 1)
                if best is None or key < best:
                    best = key
                    bl = [t]
                elif key == best:
                    bl.append(t)
            t = rnd.choice(bl)
            ops, L = T[t]
            s = 1
            for k, w, p in ops:
                v = (A[k] if w else W[k]) + 2 - p
                if v > s:
                    s = v
            for k, w, p in ops:
                tt = s + p - 1
                if tt > A[k]:
                    A[k] = tt
                if w and tt > W[k]:
                    W[k] = tt
            if s + L - 1 > ms:
                ms = s + L - 1
            seq.append(t)
            rem.remove(t)
        return seq

    bseq = None
    bc = None
    for _ in range(20):
        g = greedy()
        c = cost(g)
        if bc is None or c < bc:
            bc = c
            bseq = g
    seq = bseq[:]
    cur = bc
    T0 = 1.0
    temp = T0
    sa_t0 = _time.time()
    sa_budget = budget - (sa_t0 - t_start)
    it = 0
    while True:
        it += 1
        if (it & 255) == 0:
            el = _time.time() - sa_t0
            if el > sa_budget:
                break
            temp = T0 * (1 - el / sa_budget) + 0.01
        i = rnd.randrange(n)
        j = rnd.randrange(n)
        if i == j:
            continue
        if rnd.random() < 0.5:
            x = seq.pop(i)
            seq.insert(j, x)
            mv = 0
        else:
            seq[i], seq[j] = seq[j], seq[i]
            mv = 1
        c = cost(seq)
        if c <= cur or rnd.random() < _math.exp((cur - c) / temp):
            cur = c
            if c < bc:
                bc = c
                bseq = seq[:]
        else:
            if mv == 0:
                x = seq.pop(j)
                seq.insert(i, x)
            else:
                seq[i], seq[j] = seq[j], seq[i]
    return workload.get_opt_seq_cost(bseq), bseq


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
