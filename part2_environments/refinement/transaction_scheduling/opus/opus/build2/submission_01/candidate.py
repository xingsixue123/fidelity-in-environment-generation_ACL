import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math

TIME_PER_WORKLOAD = 120.0

def _prep(workload):
    keymap = {}
    T = []
    for txn in workload.txns:
        ops = []
        L = 0
        for (t, k, pos, l) in txn:
            if k not in keymap:
                keymap[k] = len(keymap)
            ops.append((keymap[k], t == 'w', pos))
            L = l
        T.append((tuple(ops), L))
    return T, len(keymap)


def _cost(T, nk, seq):
    W = [-1] * nk
    R = [-1] * nk
    P = [False] * nk
    best = 0
    for i in seq:
        ops, L = T[i]
        s = 1
        for k, w, pos in ops:
            if P[k]:
                if w:
                    m = W[k] if W[k] > R[k] else R[k]
                    ks = m + 1
                else:
                    ks = W[k] + 1 if W[k] >= 0 else 0
                v = ks - pos + 1
                if v > s:
                    s = v
        for k, w, pos in ops:
            t = s + pos - 1
            P[k] = True
            if w:
                W[k] = t
                R[k] = -1
            elif t > R[k]:
                R[k] = t
        e = s + L - 1
        if e > best:
            best = e
    return best


def _greedy(T, nk, n, rng):
    rem = list(range(n))
    start = rng.randrange(n)
    seq = [start]
    rem.remove(start)
    while rem:
        best = None
        for t in rem:
            c = _cost(T, nk, seq + [t])
            key = (c, rng.random())
            if best is None or key < best[0]:
                best = (key, t)
        seq.append(best[1])
        rem.remove(best[1])
    return seq


def _sa(T, nk, seq, tl, rng, T0=2.0, T1=0.05):
    n = len(seq)
    cur = _cost(T, nk, seq)
    best = cur
    bs = seq[:]
    t0 = _time.time()
    it = 0
    temp = T0
    while True:
        if it & 255 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1:
                break
            temp = T0 * (T1 / T0) ** el
        it += 1
        s = seq[:]
        r = rng.random()
        if r < 0.5:
            i = rng.randrange(n); j = rng.randrange(n)
            x = s.pop(i); s.insert(j, x)
        elif r < 0.8:
            i = rng.randrange(n); j = rng.randrange(n)
            s[i], s[j] = s[j], s[i]
        else:
            i = rng.randrange(n); j = rng.randrange(n)
            k = rng.randint(1, 4)
            blk = s[i:i + k]; del s[i:i + k]; s[j:j] = blk
        c = _cost(T, nk, s)
        if c <= cur or rng.random() < _math.exp((cur - c) / temp):
            seq = s
            cur = c
            if c < best:
                best = c
                bs = s[:]
    return best, bs


def get_best_schedule(workload, num_seqs):
    rng = random.Random(12345)
    T, nk = _prep(workload)
    n = workload.num_txns
    seq = _greedy(T, nk, n, rng)
    best, bs = _sa(T, nk, seq, TIME_PER_WORKLOAD, rng)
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
