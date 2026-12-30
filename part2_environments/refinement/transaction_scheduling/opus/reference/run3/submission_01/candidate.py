import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math

_START_TIME = None


def _build(workload):
    keyids = {}
    txns = []
    for txn in workload.txns:
        ops = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyids:
                keyids[key] = len(keyids)
            ops.append((op_type == "w", keyids[key], pos))
            L = txn_len
        txns.append((tuple(ops), L))
    return txns, len(keyids)


def _probe(km, ops):
    ts = 1
    for (w, k, pos) in ops:
        lst = km[k]
        if lst is not None:
            last = lst[-1]
            if last[0] or w:
                ks = last[2] + 1
            else:
                idx = len(lst) - 1
                while not lst[idx][0]:
                    if idx == -1:
                        break
                    idx -= 1
                ks = 0 if idx == -1 else lst[idx][2] + 1
            v = ks - pos + 1
            if v > ts:
                ts = v
    return ts


def _commit(km, ops, ts, tid):
    for (w, k, pos) in ops:
        s = ts + pos - 1
        lst = km[k]
        if lst is None:
            km[k] = [(w, s, s, tid)]
        else:
            index = len(lst) - 1
            for _ in range(len(lst)):
                (_, s2, e2, _) = lst[index]
                if e2 <= s:
                    if s2 <= s:
                        index += 1
                        break
                elif s2 <= s:
                    index += 1
                    break
                index -= 1
            if index == -1:
                (_, s2, e2, _) = lst[0]
                if s < e2 and s < s2:
                    lst.insert(0, (w, s, s, tid))
                else:
                    lst.append((w, s, s, tid))
            else:
                lst.insert(index, (w, s, s, tid))


def _cost(txns, nkeys, seq, thr):
    km = [None] * nkeys
    total = 0
    for tid in range(len(seq)):
        ops, L = txns[seq[tid]]
        ts = _probe(km, ops)
        end = ts + L - 1
        if end > total:
            total = end
            if total > thr:
                return None
        _commit(km, ops, ts, tid)
    return total


def _greedy(txns, nkeys, rnd, noise):
    n = len(txns)
    km = [None] * nkeys
    rem = list(range(n))
    seq = []
    total = 0
    while rem:
        tid = len(seq)
        best = None
        bk = None
        for c in rem:
            ops, L = txns[c]
            ts = _probe(km, ops)
            end = ts + L - 1
            key = (max(total, end), end + noise * rnd.random(), ts)
            if bk is None or key < bk:
                bk = key
                best = (c, ts, end)
        c, ts, end = best
        rem.remove(c)
        seq.append(c)
        _commit(km, txns[c][0], ts, tid)
        if end > total:
            total = end
    return total, seq


def _anneal(txns, nkeys, seq, cur_cost, budget, rnd, T0, T1):
    N = len(seq)
    cur = seq[:]
    fc = cur_cost
    best = cur[:]
    bm = fc
    t0 = _time.time()
    while True:
        el = (_time.time() - t0) / budget
        if el >= 1:
            break
        T = T0 * (T1 / T0) ** el
        for _ in range(30):
            s = cur[:]
            i = rnd.randrange(N)
            j = rnd.randrange(N)
            if i == j:
                continue
            if rnd.random() < 0.5:
                x = s.pop(i)
                s.insert(j, x)
            else:
                s[i], s[j] = s[j], s[i]
            thr = fc - T * _math.log(1.0 - rnd.random())
            fs = _cost(txns, nkeys, s, thr)
            if fs is not None:
                cur, fc = s, fs
                if fs < bm:
                    bm = fs
                    best = s[:]
    return bm, best


def get_best_schedule(workload, num_seqs):
    """
    Greedy construction (append the txn giving the smallest makespan / end time)
    followed by simulated annealing over insertion/swap moves using an exact
    fast re-implementation of the cost model.
    """
    global _START_TIME
    if _START_TIME is None:
        _START_TIME = _time.time()
    rnd = random.Random(12345 + workload.num_txns)
    txns, nkeys = _build(workload)
    # pick budget according to workload heaviness
    nops = sum(len(o) for o, _ in txns)
    weight = nops / float(max(1, len(txns)))
    if weight >= 10:
        budget = 22.0
    else:
        budget = 8.0
    t0 = _time.time()
    best = None
    for _ in range(10):
        g = _greedy(txns, nkeys, rnd, 2.0)
        if best is None or g[0] < best[0]:
            best = g
    remaining = budget - (_time.time() - t0)
    bm, bseq = _anneal(txns, nkeys, best[1], best[0], max(0.5, remaining), rnd, 2.0, 0.05)
    true = workload.get_opt_seq_cost(bseq)
    if true > best[0]:
        bm, bseq = best[0], best[1]
        true = workload.get_opt_seq_cost(bseq)
    return true, bseq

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
