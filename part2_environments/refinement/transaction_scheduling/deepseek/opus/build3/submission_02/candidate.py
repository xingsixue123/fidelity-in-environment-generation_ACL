import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import os
import time
import math


def _prepare(workload):
    keymap = {}
    txns = []
    Ls = []
    for txn in workload.txns:
        d = {}
        for typ, key, pos, L in txn:
            ki = keymap.get(key)
            if ki is None:
                ki = len(keymap)
                keymap[key] = ki
            lst = d.get(ki)
            if lst is None:
                d[ki] = [pos, pos, 0, 0, 1 if typ == 'w' else 0]
            else:
                if pos > lst[0]:
                    lst[0] = pos
                if pos < lst[1]:
                    lst[1] = pos
                if typ == 'w':
                    lst[4] = 1
                    if pos > lst[2]:
                        lst[2] = pos
                    if pos < lst[3] or lst[3] == 0:
                        lst[3] = pos
        items = []
        for k, v in d.items():
            mp, _, maxw, minw, hasw = v
            minr = 0
            # recompute min read pos if any read exists
            items.append((k, mp, minw, maxw, 0))
        txns.append(items)
        Ls.append(txn[0][3] if txn else 0)
    return txns, Ls, len(keymap)


def _prepare_fast(workload):
    keymap = {}
    txns = []
    Ls = []
    for txn in workload.txns:
        d = {}
        for typ, key, pos, L in txn:
            ki = keymap.get(key)
            if ki is None:
                ki = len(keymap)
                keymap[key] = ki
            rec = d.get(ki)
            if rec is None:
                if typ == 'w':
                    d[ki] = [pos, pos, pos, 0]
                else:
                    d[ki] = [pos, 0, 0, pos]
            else:
                if pos > rec[0]:
                    rec[0] = pos
                if typ == 'w':
                    if pos > rec[1]:
                        rec[1] = pos
                    if rec[2] == 0 or pos < rec[2]:
                        rec[2] = pos
                else:
                    if rec[3] == 0 or pos < rec[3]:
                        rec[3] = pos
        items = [(k, v[0], v[2], v[1], v[3]) for k, v in d.items()]
        txns.append(items)
        Ls.append(txn[0][3] if txn else 0)
    return txns, Ls, len(keymap)


def _eval_perm(txns, Ls, K, perm):
    M = [0] * K
    W = [0] * K
    maxend = 0
    for t in perm:
        s = 1
        for k, mp, minw, maxw, minr in txns[t]:
            m = M[k]
            if m:
                if minw:
                    c = m - minw + 2
                    if c > s:
                        s = c
                if minr:
                    w = W[k]
                    if w:
                        c = w - minr + 2
                        if c > s:
                            s = c
        e = s + Ls[t]
        if e > maxend:
            maxend = e
        for k, mp, minw, maxw, minr in txns[t]:
            v = s + mp - 1
            if v > M[k]:
                M[k] = v
            if maxw:
                wv = s + maxw - 1
                if wv > W[k]:
                    W[k] = wv
    return maxend - 1


def _sa_worker(args):
    txns, Ls, K, seed, budget, init_perm = args
    rng = random.Random(seed)
    n = len(txns)
    if init_perm is None:
        cur = list(range(n))
        rng.shuffle(cur)
    else:
        cur = list(init_perm)
    curc = _eval_perm(txns, Ls, K, cur)
    best = cur[:]
    bestc = curc
    t0 = time.time()
    # varied temperature schedules
    T0 = 2.0 + (seed % 7)
    T1 = 0.005 + 0.005 * (seed % 3)
    it = 0
    while True:
        if (it & 63) == 0:
            el = time.time() - t0
            if el >= budget:
                break
            frac = el / budget
            T = T0 * ((T1 / T0) ** frac)
        it += 1
        i = rng.randrange(n)
        j = rng.randrange(n)
        if i == j:
            continue
        cand = cur.copy()
        r = rng.random()
        if r < 0.42:
            cand[i], cand[j] = cand[j], cand[i]
        elif r < 0.78:
            x = cand.pop(i)
            cand.insert(j, x)
        elif r < 0.90:
            a, b = (i, j) if i < j else (j, i)
            cand[a:b+1] = reversed(cand[a:b+1])
        else:
            a, b = (i, j) if i < j else (j, i)
            if b - a > 8:
                b = a + 8
            for p in range(b, a, -1):
                q = rng.randrange(a, p + 1)
                cand[p], cand[q] = cand[q], cand[p]
        c = _eval_perm(txns, Ls, K, cand)
        d = c - curc
        if d <= 0 or rng.random() < math.exp(-d / T):
            cur = cand
            curc = c
            if c < bestc:
                bestc = c
                best = cand[:]
    return bestc, best


def _greedy_construct(txns, Ls, K, rng, noise=0.0):
    n = len(txns)
    rem = list(range(n))
    perm = []
    M = [0] * K
    W = [0] * K
    for _ in range(n):
        bt = None
        bkey = None
        bs = 1
        for t in rem:
            s = 1
            for k, mp, minw, maxw, minr in txns[t]:
                m = M[k]
                if m:
                    if minw:
                        c = m - minw + 2
                        if c > s:
                            s = c
                    if minr:
                        w = W[k]
                        if w:
                            c = w - minr + 2
                            if c > s:
                                s = c
            e = s + Ls[t] - 1
            key = e + (rng.random() * noise if noise else 0.0)
            if bkey is None or key < bkey:
                bkey = key
                bt = t
                bs = s
        perm.append(bt)
        rem.remove(bt)
        for k, mp, minw, maxw, minr in txns[bt]:
            v = bs + mp - 1
            if v > M[k]:
                M[k] = v
            if maxw:
                wv = bs + maxw - 1
                if wv > W[k]:
                    W[k] = wv
    return perm


def get_best_schedule(workload, num_seqs):
    """
    Find a low-makespan transaction ordering using greedy construction plus
    parallel simulated annealing.
    """
    txns, Ls, K = _prepare_fast(workload)
    n = len(txns)
    if n <= 1:
        return (Ls[0] if n else 0, list(range(n)))

    budget = 15.0
    try:
        ncpu = os.cpu_count() or 1
    except Exception:
        ncpu = 1
    nworkers = min(8, max(1, ncpu))

    # seed from a few randomized greedy constructions
    rng = random.Random(1234567)
    initial = None
    if n > 20:
        bestg = None
        bestgc = 10**9
        for _ in range(3):
            p = _greedy_construct(txns, Ls, K, rng, noise=1.5)
            c = _eval_perm(txns, Ls, K, p)
            if c < bestgc:
                bestgc = c
                bestg = p
        initial = bestg

    seeds = [101 + i * 7919 for i in range(nworkers)]
    tasks = [(txns, Ls, K, seeds[i], budget, initial if i % 2 == 0 else None)
             for i in range(nworkers)]
    bestc = 10**9
    bestp = None
    if nworkers > 1:
        try:
            import multiprocessing as mp
            ctx = mp.get_context('fork')
            with ctx.Pool(nworkers) as pool:
                results = pool.map(_sa_worker, tasks)
            for c, p in results:
                if c < bestc:
                    bestc = c
                    bestp = p
        except Exception:
            bestc = 10**9
            bestp = None
    if bestp is None:
        bestc, bestp = _sa_worker((txns, Ls, K, 101, budget, initial))
    return bestc, bestp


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
