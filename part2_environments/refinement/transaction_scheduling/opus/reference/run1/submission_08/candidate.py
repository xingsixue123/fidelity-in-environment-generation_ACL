import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math

_NEG = -10 ** 9
_T_START = [None]
_TOTAL_BUDGET = 54.0
_CALLS = [0]
_SHARES = [0.62, 0.12, 1.0]


def _conflict_matrix(workload):
    """col[v][u] = D[u][v] = min offset of start(v) - start(u) when u precedes v in the
    sequence and they conflict (u's op on key k at pos pu, v's at pv, not both reads:
    v's op must come strictly after u's -> start_v >= start_u + pu - pv + 1).
    The simulator's makespan equals the longest path in this DAG (+ txn length)."""
    n = workload.num_txns
    acc = []
    for txn in workload.txns:
        d = {}
        for (t, k, pos, l) in txn:
            d.setdefault(k, []).append((t == 'w', pos))
        acc.append(d)
    col = [[_NEG] * n for _ in range(n)]
    for u in range(n):
        au = acc[u]
        for v in range(n):
            if u == v:
                continue
            av = acc[v]
            best = _NEG
            for k, lu in au.items():
                lv = av.get(k)
                if lv is None:
                    continue
                for (wu, pu) in lu:
                    for (wv, pv) in lv:
                        if wu or wv:
                            x = pu - pv + 1
                            if x > best:
                                best = x
            col[v][u] = best
    row = [[col[v][u] for v in range(n)] for u in range(n)]
    L1 = [(workload.txns[v][0][3] - 1) if workload.txns[v] else 0 for v in range(n)]
    return col, row, L1


def _forward(col, cm, c, lo, S, PM, m):
    """Heads: S[i] = earliest start of txn at position i (exact list schedule)."""
    pm = PM[lo - 1] if lo else _NEG
    for i in range(lo, m):
        v = c[i]
        cv = col[v]
        mv = cm[v]
        st = 1
        j = i - 1
        while j >= 0:
            if PM[j] + mv <= st:
                break
            x = S[j] + cv[c[j]]
            if x > st:
                st = x
            j -= 1
        S[i] = st
        if st > pm:
            pm = st
        PM[i] = pm


def _backward(row, rm, L1, c, hi, Q, QM, m):
    """Tails: Q[i] = longest path from start of txn at position i to the makespan."""
    qm = QM[hi + 1] if hi + 1 < m else _NEG
    for i in range(hi, -1, -1):
        v = c[i]
        rv = row[v]
        mv = rm[v]
        q = L1[v]
        w = i + 1
        while w < m:
            if QM[w] + mv <= q:
                break
            x = Q[w] + rv[c[w]]
            if x > q:
                q = x
            w += 1
        Q[i] = q
        if q > qm:
            qm = q
        QM[i] = qm


def _greedy(col, cm, L1, n):
    """Earliest-finish greedy construction."""
    seq = []
    S = []
    PM = []
    rem = list(range(n))
    pm = _NEG
    while rem:
        bv = None
        bi = 0
        bst = 1
        i = len(seq)
        for idx, v in enumerate(rem):
            cv = col[v]
            mv = cm[v]
            st = 1
            j = i - 1
            while j >= 0:
                if PM[j] + mv <= st:
                    break
                x = S[j] + cv[seq[j]]
                if x > st:
                    st = x
                j -= 1
            val = (st + L1[v], st)
            if bv is None or val < bv:
                bv = val
                bi = idx
                bst = st
        v = rem.pop(bi)
        seq.append(v)
        S.append(bst)
        if bst > pm:
            pm = bst
        PM.append(pm)
    return seq


def _ruin_recreate(D, seq, budget, rng, kmin=2, kmax=8, TT=0.3):
    """Large-neighbourhood search. Remove k related txns, re-insert each at its best
    position. With heads S and tails Q of the partial sequence, inserting t at p gives
    makespan max(ms(c), H_p(t) + T_p(t)), so all positions are scored in O(n)."""
    col, row, L1 = D
    n = len(seq)
    cm = [max(x) for x in col]
    rm = [max(x) for x in row]
    nbr = [set(u for u in range(n) if col[v][u] > _NEG or row[v][u] > _NEG) for v in range(n)]
    cur = list(seq)
    S = [0] * n
    PM = [0] * n
    _forward(col, cm, cur, 0, S, PM, n)
    cms = max(S[p] + L1[cur[p]] for p in range(n))
    cse = sum(S[p] + L1[cur[p]] for p in range(n))
    inv = 1.0 / (n * max(cms, 1))
    cc = cms + cse * inv
    best = cur[:]
    bms = cms
    if n < 3:
        return bms, best
    t0 = _time.time()
    rr = rng.random
    ri = rng.randrange
    log = _math.log
    hi_k = max(2, min(kmax, n - 1))
    lo_k = max(1, min(kmin, hi_k))
    while _time.time() - t0 < budget:
        k = lo_k + ri(hi_k - lo_k + 1)
        rem = [cur[ri(n)]]
        rs = set(rem)
        tries = 0
        while len(rem) < k and tries < 1000:
            tries += 1
            t = cur[ri(n)]
            if t in rs:
                continue
            if t in nbr[rem[ri(len(rem))]] or rr() < 0.1:
                rem.append(t)
                rs.add(t)
        c = [x for x in cur if x not in rs]
        rng.shuffle(rem)
        m = len(c)
        S = [0] * m
        PM = [0] * m
        Q = [0] * m
        QM = [0] * m
        if m:
            _forward(col, cm, c, 0, S, PM, m)
            _backward(row, rm, L1, c, m - 1, Q, QM, m)
        for t in rem:
            msc = 0
            for p in range(m):
                e = S[p] + Q[p]
                if e > msc:
                    msc = e
            ct = col[t]
            rt = row[t]
            H = [1] * (m + 1)
            h = 1
            for p in range(m):
                x = S[p] + ct[c[p]]
                if x > h:
                    h = x
                H[p + 1] = h
            tl = L1[t]
            b0 = None
            b1 = None
            bp = 0
            cnt = 0
            for p in range(m, -1, -1):
                if p < m:
                    x = rt[c[p]] + Q[p]
                    if x > tl:
                        tl = x
                th = H[p] + tl
                v1 = th if th > msc else msc
                if b0 is None or v1 < b0 or (v1 == b0 and th < b1):
                    b0 = v1
                    b1 = th
                    bp = p
                    cnt = 1
                elif v1 == b0 and th == b1:
                    cnt += 1
                    if ri(cnt) == 0:
                        bp = p
            c.insert(bp, t)
            S.insert(bp, 0)
            PM.insert(bp, 0)
            Q.insert(bp, 0)
            QM.insert(bp, 0)
            m += 1
            _forward(col, cm, c, bp, S, PM, m)
            _backward(row, rm, L1, c, bp, Q, QM, m)
        ms = 0
        se = 0
        for p in range(m):
            e = S[p] + L1[c[p]]
            se += e
            if e > ms:
                ms = e
        v = ms + se * inv
        if v <= cc - TT * log(1.0 - rr()):
            cur = c
            cc = v
            if ms < bms:
                bms = ms
                best = c[:]
    return bms, best


def get_best_schedule(workload, num_seqs):
    """
    Exact longest-path model of the simulator + ruin-and-recreate local search
    (related removal, O(n) best re-insertion via heads/tails), time-boxed.
    """
    n = workload.num_txns
    if _T_START[0] is None:
        _T_START[0] = _time.time()
    k = _CALLS[0]
    _CALLS[0] += 1
    remaining = _TOTAL_BUDGET - (_time.time() - _T_START[0])
    share = _SHARES[k] if k < len(_SHARES) else 1.0
    budget = max(1.0, remaining * share)
    t0 = _time.time()
    if n <= 1:
        seq = list(range(n))
        return workload.get_opt_seq_cost(seq), seq
    D = _conflict_matrix(workload)
    col, row, L1 = D
    cm = [max(x) for x in col]
    seq = _greedy(col, cm, L1, n)
    rng = random.Random(12345 + k)
    left = budget - (_time.time() - t0)
    bms, best = _ruin_recreate(D, seq, max(0.5, left), rng)
    assert sorted(best) == list(range(n))
    return workload.get_opt_seq_cost(best), best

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
