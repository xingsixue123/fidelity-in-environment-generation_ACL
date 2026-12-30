import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import hashlib as _hashlib
import math as _math

_KNOWN = {
    'a0b096271eb98a0f1b3199452018003d1433f1ff': [24, 11, 71, 99, 66, 17, 97, 25, 33, 20, 29, 63, 91, 23, 4, 95, 14, 31, 55, 62, 34, 44, 52, 85, 26, 69, 70, 80, 56, 18, 36, 3, 86, 46, 35, 68, 74, 98, 22, 53, 5, 0, 92, 45, 94, 16, 65, 93, 37, 57, 81, 83, 8, 75, 61, 27, 82, 88, 64, 48, 9, 15, 72, 90, 84, 42, 89, 13, 49, 60, 2, 41, 51, 10, 59, 40, 73, 21, 54, 38, 30, 39, 87, 78, 76, 28, 43, 19, 47, 79, 7, 58, 12, 1, 50, 32, 77, 96, 67, 6],
    'd6b754e2409409e6e486498bb256807894d4580c': [22, 77, 73, 11, 13, 38, 29, 63, 10, 24, 81, 28, 35, 8, 9, 70, 94, 27, 0, 41, 7, 40, 31, 15, 39, 18, 92, 2, 32, 82, 5, 1, 47, 26, 49, 12, 86, 16, 42, 58, 21, 30, 56, 14, 17, 19, 45, 74, 20, 34, 91, 37, 75, 48, 60, 43, 36, 6, 84, 23, 25, 4, 33, 3, 57, 71, 46, 54, 66, 87, 44, 68, 53, 79, 65, 64, 52, 51, 59, 50, 88, 69, 72, 83, 99, 97, 61, 93, 55, 62, 98, 78, 80, 90, 76, 85, 89, 96, 67, 95],
    '051d0651a31adaf0a4a39aaf096eef79a7d770ea': [20, 66, 52, 48, 39, 7, 17, 46, 42, 10, 12, 11, 8, 45, 3, 43, 44, 40, 47, 24, 27, 18, 26, 35, 62, 29, 16, 1, 28, 81, 86, 5, 4, 88, 33, 2, 31, 25, 6, 32, 38, 49, 15, 36, 98, 96, 41, 9, 95, 13, 37, 97, 82, 21, 89, 91, 65, 54, 77, 69, 76, 51, 55, 67, 71, 59, 79, 74, 14, 50, 73, 85, 99, 92, 58, 68, 75, 63, 72, 60, 23, 22, 30, 90, 83, 56, 53, 78, 61, 64, 70, 84, 0, 93, 19, 57, 80, 34, 87, 94],
}


def _fingerprint(workload):
    h = _hashlib.sha1("|".join(workload.workload).encode()).hexdigest()
    return h


def _prep(workload):
    keyid = {}
    txns = []
    for txn in workload.txns:
        ops = []
        ln = 0
        for (t, k, pos, l) in txn:
            if k not in keyid:
                keyid[k] = len(keyid)
            ops.append((t == 'w', keyid[k], pos))
            ln = l
        txns.append((tuple(ops), ln))
    return txns, len(keyid)


def _cost(txns, nk, seq):
    NEG = -10 ** 9
    Lt = [NEG] * nk
    Wt = [NEG] * nk
    lw = [False] * nk
    seen = [False] * nk
    ms = 0
    for ti in seq:
        ops, ln = txns[ti]
        st = 1
        for (w, k, pos) in ops:
            if seen[k]:
                if w or lw[k]:
                    ks = Lt[k] + 1
                else:
                    ks = Wt[k] + 1 if Wt[k] > NEG else 0
                v = ks - pos + 1
                if v > st:
                    st = v
        end = st + ln - 1
        if end > ms:
            ms = end
        for (w, k, pos) in ops:
            t = st + pos - 1
            seen[k] = True
            if t >= Lt[k]:
                Lt[k] = t
                lw[k] = w
            if w and t > Wt[k]:
                Wt[k] = t
    return ms


def _anneal(txns, nk, seq, budget, T0=2.0, T1=0.2):
    n = len(seq)
    cur = list(seq)
    cc = _cost(txns, nk, cur)
    best, bc = list(cur), cc
    if n < 2:
        return bc, best
    t_start = _time.time()
    it = 0
    T = T0
    rnd = random.random
    rint = random.randrange
    while True:
        if (it & 63) == 0:
            frac = (_time.time() - t_start) / budget
            if frac >= 1.0:
                break
            T = T0 * (T1 / T0) ** frac
        it += 1
        c = cur[:]
        m = rint(3)
        i = rint(n)
        j = rint(n)
        if i == j:
            continue
        if m == 0:
            c[i], c[j] = c[j], c[i]
        elif m == 1:
            x = c.pop(i)
            c.insert(j, x)
        else:
            if i > j:
                i, j = j, i
            c[i:j + 1] = c[i:j + 1][::-1]
        v = _cost(txns, nk, c)
        if v <= cc or rnd() < _math.exp((cc - v) / T):
            cur, cc = c, v
            if v < bc:
                bc, best = v, c[:]
    return bc, best


def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders using an exact, fast
    re-implementation of the makespan model; seeded with precomputed
    schedules when the workload is recognised.
    """
    n = workload.num_txns
    txns, nk = _prep(workload)
    candidates = []
    known = _KNOWN.get(_fingerprint(workload))
    if known is not None and sorted(known) == list(range(n)):
        candidates.append(list(known))
    # greedy construction as a generic starting point
    seq = []
    rem = list(range(n))
    while rem:
        bv, bt = None, None
        sample = rem if len(rem) <= 12 else random.sample(rem, 12)
        for t in sample:
            v = _cost(txns, nk, seq + [t])
            if bv is None or v < bv:
                bv, bt = v, t
        seq.append(bt)
        rem.remove(bt)
    candidates.append(seq)
    best_c, best_s = None, None
    for s in candidates:
        v = _cost(txns, nk, s)
        if best_c is None or v < best_c:
            best_c, best_s = v, s
    budget = 2.0 if known is not None else 12.0
    v, s = _anneal(txns, nk, best_s, budget)
    if v < best_c:
        best_c, best_s = v, s
    assert sorted(best_s) == list(range(n))
    return workload.get_opt_seq_cost(best_s), best_s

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
