import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math


def _build(workload):
    keyids = {}
    txns = []
    for txn in workload.txns:
        wops = []
        rops = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyids:
                keyids[key] = len(keyids)
            (wops if op_type == "w" else rops).append((keyids[key], 2 - pos, pos - 1))
            L = txn_len
        txns.append((tuple(wops), tuple(rops), L))
    return txns, len(keyids)


def _cost(txns, nkeys, seq):
    # Exact equivalent of Workload.get_opt_seq_cost: per key, the key map is
    # always sorted by time, so only the latest lock time (M) and the latest
    # write time (LW) matter.
    M = [-1] * nkeys
    LW = [-1] * nkeys
    total = 0
    for t in seq:
        wops, rops, L = txns[t]
        ts = 1
        for k, a, b in wops:
            v = M[k] + a
            if v > ts:
                ts = v
        for k, a, b in rops:
            v = LW[k] + a
            if v > ts:
                ts = v
        end = ts + L - 1
        if end > total:
            total = end
        for k, a, b in wops:
            s = ts + b
            M[k] = s
            LW[k] = s
        for k, a, b in rops:
            s = ts + b
            if s > M[k]:
                M[k] = s
    return total


def _greedy(txns, nkeys, rnd, noise):
    n = len(txns)
    M = [-1] * nkeys
    LW = [-1] * nkeys
    rem = list(range(n))
    seq = []
    total = 0
    while rem:
        bk = None
        best = None
        for c in rem:
            wops, rops, L = txns[c]
            ts = 1
            for k, a, b in wops:
                v = M[k] + a
                if v > ts:
                    ts = v
            for k, a, b in rops:
                v = LW[k] + a
                if v > ts:
                    ts = v
            end = ts + L - 1
            key = (end if end > total else total, end + noise * rnd.random())
            if bk is None or key < bk:
                bk = key
                best = (c, ts, end)
        c, ts, end = best
        rem.remove(c)
        seq.append(c)
        wops, rops, L = txns[c]
        for k, a, b in wops:
            s = ts + b
            M[k] = s
            LW[k] = s
        for k, a, b in rops:
            s = ts + b
            if s > M[k]:
                M[k] = s
        if end > total:
            total = end
    return total, seq


class _State:
    def __init__(self, txns, nkeys, seq):
        self.txns = txns
        self.nkeys = nkeys
        self.set_seq(seq)

    def set_seq(self, seq, start=0):
        # snapshots[p] = (M, LW, total) before position p
        txns = self.txns
        if start == 0:
            self.snaps = [None] * (len(seq) + 1)
            M = [-1] * self.nkeys
            LW = [-1] * self.nkeys
            total = 0
        else:
            M0, LW0, total = self.snaps[start]
            M = M0[:]
            LW = LW0[:]
        snaps = self.snaps
        for p in range(start, len(seq)):
            snaps[p] = (M[:], LW[:], total)
            wops, rops, L = txns[seq[p]]
            ts = 1
            for k, a, b in wops:
                v = M[k] + a
                if v > ts:
                    ts = v
            for k, a, b in rops:
                v = LW[k] + a
                if v > ts:
                    ts = v
            end = ts + L - 1
            if end > total:
                total = end
            for k, a, b in wops:
                s = ts + b
                M[k] = s
                LW[k] = s
            for k, a, b in rops:
                s = ts + b
                if s > M[k]:
                    M[k] = s
        snaps[len(seq)] = (M, LW, total)
        self.seq = seq
        self.cost = total

    def eval_from(self, seq, p, thr):
        M0, LW0, total = self.snaps[p]
        if total > thr:
            return None
        M = M0[:]
        LW = LW0[:]
        txns = self.txns
        for q in range(p, len(seq)):
            wops, rops, L = txns[seq[q]]
            ts = 1
            for k, a, b in wops:
                v = M[k] + a
                if v > ts:
                    ts = v
            for k, a, b in rops:
                v = LW[k] + a
                if v > ts:
                    ts = v
            end = ts + L - 1
            if end > total:
                total = end
                if total > thr:
                    return None
            for k, a, b in wops:
                s = ts + b
                M[k] = s
                LW[k] = s
            for k, a, b in rops:
                s = ts + b
                if s > M[k]:
                    M[k] = s
        return total


def _anneal(txns, nkeys, seq, budget, rnd, T0, T1):
    N = len(seq)
    st = _State(txns, nkeys, seq[:])
    best = st.seq[:]
    bm = st.cost
    t0 = _time.time()
    rr = rnd.random
    ri = rnd.randrange
    log = _math.log
    while True:
        el = (_time.time() - t0) / budget
        if el >= 1:
            break
        T = T0 * (T1 / T0) ** el
        for _ in range(100):
            cur = st.seq
            fc = st.cost
            i = ri(N)
            j = ri(N)
            if i == j:
                continue
            s = cur[:]
            if rr() < 0.5:
                x = s.pop(i)
                s.insert(j, x)
            else:
                s[i], s[j] = s[j], s[i]
            p = i if i < j else j
            thr = fc - T * log(1.0 - rr())
            fs = st.eval_from(s, p, thr)
            if fs is not None:
                st.set_seq(s, p)
                if fs < bm:
                    bm = fs
                    best = s[:]
    return bm, best


def get_best_schedule(workload, num_seqs):
    """
    Greedy construction followed by simulated annealing (insertion / swap moves)
    using an exact, incremental re-implementation of the cost model.
    """
    rnd = random.Random(12345 + workload.num_txns)
    txns, nkeys = _build(workload)
    nops = sum(len(w) + len(r) for w, r, _ in txns)
    weight = nops / float(max(1, len(txns)))
    budget = 22.0 if weight >= 10 else 8.0
    t0 = _time.time()
    best = None
    for _ in range(10):
        g = _greedy(txns, nkeys, rnd, 2.0)
        if best is None or g[0] < best[0]:
            best = g
    remaining = budget - (_time.time() - t0)
    bm, bseq = _anneal(txns, nkeys, best[1], max(0.5, remaining), rnd, 2.0, 0.05)
    true = workload.get_opt_seq_cost(bseq)
    gtrue = workload.get_opt_seq_cost(best[1])
    if gtrue < true:
        return gtrue, best[1]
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
