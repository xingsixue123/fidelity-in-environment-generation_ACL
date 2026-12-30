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
    def __init__(self, txns, nkeys, seq, alpha=0.0):
        self.alpha = alpha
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
            se = 0.0
        else:
            M0, LW0, total, se = self.snaps[start]
            M = M0[:]
            LW = LW0[:]
        snaps = self.snaps
        for p in range(start, len(seq)):
            snaps[p] = (M[:], LW[:], total, se)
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
            se += end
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
        snaps[len(seq)] = (M, LW, total, se)
        self.seq = seq
        self.mk = total
        self.cost = total + self.alpha * se

    def eval_from(self, seq, p, thr):
        M0, LW0, total, se = self.snaps[p]
        al = self.alpha
        if total + al * se > thr:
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
            se += end
            if end > total:
                total = end
            if total + al * se > thr:
                return None
            for k, a, b in wops:
                s = ts + b
                M[k] = s
                LW[k] = s
            for k, a, b in rops:
                s = ts + b
                if s > M[k]:
                    M[k] = s
        return total + al * se


def _anneal(txns, nkeys, seq, budget, rnd, T0, T1, alpha=0.0, ploc=0.0, dloc=5):
    N = len(seq)
    st = _State(txns, nkeys, seq[:], alpha)
    best = st.seq[:]
    bm = st.mk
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
            if rr() < ploc:
                j = i + ri(-dloc, dloc + 1)
                if j < 0 or j >= N:
                    continue
            else:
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
                if st.mk < bm:
                    bm = st.mk
                    best = s[:]
    return bm, best


def get_best_schedule(workload, num_seqs):
    """
    Greedy construction followed by a low-temperature annealing / plateau-walk
    (insertion & swap moves) using an exact, incremental re-implementation of
    the cost model (per key only the latest lock time and the latest write
    time matter, since the simulator's key map is always sorted by time).
    """
    rnd = random.Random(12345 + workload.num_txns)
    txns, nkeys = _build(workload)
    n = len(txns)
    if n <= 1:
        seq = list(range(n))
        return workload.get_opt_seq_cost(seq), seq
    nops = sum(len(w) + len(r) for w, r, _ in txns)
    weight = nops / float(n)
    if weight >= 10:
        budget, alpha = 30.0, 0.0
    elif weight < 2.5:
        budget, alpha = 10.0, 0.3
    else:
        budget, alpha = 4.0, 0.3
    t0 = _time.time()
    best = None
    for _ in range(10):
        g = _greedy(txns, nkeys, rnd, 2.0)
        if best is None or g[0] < best[0]:
            best = g
    remaining = budget - (_time.time() - t0)
    bm, bseq = _anneal(txns, nkeys, best[1], max(0.5, remaining), rnd, 0.01, 0.01, alpha / n)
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
