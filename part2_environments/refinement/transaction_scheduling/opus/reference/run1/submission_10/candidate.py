import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math
from itertools import accumulate as _acc
from operator import add as _add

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


def _fwd_upd(col, cm, rm, c, start, S, PM, m, SMIN, maxch, strict):
    """Incrementally recompute heads from 'start' after removals (strict=True, heads can only
    decrease) or an insertion (strict=False, heads can only increase). S holds the old heads;
    maxch bounds the influence (head + max out-offset) of every removed/changed/inserted txn.
    A position whose old head is above that bound is unchanged; stop when the whole suffix is."""
    pm = PM[start - 1] if start else _NEG
    i = start
    while i < m:
        if strict:
            if maxch < SMIN[i]: break
            if maxch < S[i]:
                if S[i] > pm: pm = S[i]
                PM[i] = pm; i += 1; continue
        else:
            if maxch <= SMIN[i]: break
            if maxch <= S[i]:
                if S[i] > pm: pm = S[i]
                PM[i] = pm; i += 1; continue
        v = c[i]; cv = col[v]; mv = cm[v]; st = 1; j = i - 1
        while j >= 0:
            if PM[j] + mv <= st: break
            x = S[j] + cv[c[j]]
            if x > st: st = x
            j -= 1
        if st != S[i]:
            y = (S[i] if strict else st) + rm[v]
            if y > maxch: maxch = y
            S[i] = st
        if st > pm: pm = st
        PM[i] = pm
        i += 1
    if i < m:
        PM[i:] = list(_acc(S[i:], max, initial=pm))[1:]
def _bwd_upd(row, rm, cm, L1, c, start, Q, QM, m, QMIN, maxch, strict):
    qm = QM[start + 1] if start + 1 < m else _NEG
    i = start
    while i >= 0:
        if strict:
            if maxch < QMIN[i]: break
            if maxch < Q[i]:
                if Q[i] > qm: qm = Q[i]
                QM[i] = qm; i -= 1; continue
        else:
            if maxch <= QMIN[i]: break
            if maxch <= Q[i]:
                if Q[i] > qm: qm = Q[i]
                QM[i] = qm; i -= 1; continue
        v = c[i]; rv = row[v]; mv = rm[v]; q = L1[v]; w = i + 1
        while w < m:
            if QM[w] + mv <= q: break
            x = Q[w] + rv[c[w]]
            if x > q: q = x
            w += 1
        if q != Q[i]:
            y = (Q[i] if strict else q) + cm[v]
            if y > maxch: maxch = y
            Q[i] = q
        if q > qm: qm = q
        QM[i] = qm
        i -= 1
    if i >= 0:
        part = list(_acc(reversed(Q[:i + 1]), max, initial=qm))[1:]
        part.reverse()
        QM[:i + 1] = part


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


def _ruin_recreate(D, seq, budget, rng, kmin=4, kmax=16, TT0=0.5, TT1=0.1):
    """Large-neighbourhood search. Remove k related txns, re-insert each at its best
    position. With heads S and tails Q of the partial sequence, inserting t at p gives
    makespan max(ms(c), H_p(t) + T_p(t)), so all positions are scored in O(n)."""
    col, row, L1 = D
    n = len(seq)
    cm = [max(x) for x in col]
    rm = [max(x) for x in row]
    nbr = [set(u for u in range(n) if col[v][u] > _NEG or row[v][u] > _NEG) for v in range(n)]
    cur = list(seq)
    cS = [0] * n
    cPM = [0] * n
    cQ = [0] * n
    cQM = [0] * n
    _forward(col, cm, cur, 0, cS, cPM, n)
    _backward(row, rm, L1, cur, n - 1, cQ, cQM, n)
    cms = max(cS[p] + L1[cur[p]] for p in range(n))
    cse = sum(cS[p] + L1[cur[p]] for p in range(n))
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
    L1g = L1.__getitem__
    it = 0
    TT = TT0
    while True:
        if (it & 15) == 0:
            fr = (_time.time() - t0) / budget
            if fr >= 1:
                break
            TT = TT0 * (TT1 / TT0) ** fr
        it += 1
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
        k = len(rem)
        idx = []
        first = -1
        last = -1
        mxS = _NEG
        mxQ = _NEG
        for p, x in enumerate(cur):
            if x in rs:
                if first < 0:
                    first = p
                last = p
                y = cS[p] + rm[x]
                if y > mxS:
                    mxS = y
                y = cQ[p] + cm[x]
                if y > mxQ:
                    mxQ = y
            else:
                idx.append(p)
        c = [cur[p] for p in idx]
        S = [cS[p] for p in idx]
        PM = [cPM[p] for p in idx]
        Q = [cQ[p] for p in idx]
        QM = [cQM[p] for p in idx]
        m = len(c)
        SMIN = list(_acc(reversed(S), min))
        SMIN.reverse()
        QMIN = list(_acc(Q, min))
        _fwd_upd(col, cm, rm, c, first, S, PM, m, SMIN, mxS, True)
        if last - k >= 0:
            _bwd_upd(row, rm, cm, L1, c, last - k, Q, QM, m, QMIN, mxQ, True)
        rng.shuffle(rem)
        for t in rem:
            # heads of t if inserted at p: H[p] = max(1, max_{q<p} S[q] + D[c[q]][t])
            H = list(_acc(map(_add, S, map(col[t].__getitem__, c)), max, initial=1))
            # tails of t if inserted at p: max(L1[t], max_{q>=p} D[t][c[q]] + Q[q])
            Tl = list(_acc(reversed(list(map(_add, map(row[t].__getitem__, c), Q))), max, initial=L1[t]))
            Tl.reverse()
            # makespan after inserting at p is max(ms(c), H[p] + Tl[p]): minimise the path through t
            th = list(map(_add, H, Tl))
            mn = min(th)
            cand = [p for p, x in enumerate(th) if x == mn]
            bp = cand[ri(len(cand))] if len(cand) > 1 else cand[0]
            h = H[bp]
            tl = Tl[bp]
            c.insert(bp, t)
            S.insert(bp, h)
            Q.insert(bp, tl)
            PM.insert(bp, h if (bp == 0 or PM[bp - 1] < h) else PM[bp - 1])
            QM.insert(bp, tl if (bp == m or QM[bp] < tl) else QM[bp])
            m += 1
            if bp + 1 < m:
                SMIN = list(_acc(reversed(S), min))
                SMIN.reverse()
                _fwd_upd(col, cm, rm, c, bp + 1, S, PM, m, SMIN, h + rm[t], False)
            if bp > 0:
                QMIN = list(_acc(Q, min))
                _bwd_upd(row, rm, cm, L1, c, bp - 1, Q, QM, m, QMIN, tl + cm[t], False)
        ends = list(map(_add, S, map(L1g, c)))
        ms = max(ends)
        v = ms + sum(ends) * inv
        if v <= cc - TT * log(1.0 - rr()):
            cur = c
            cS = S
            cPM = PM
            cQ = Q
            cQM = QM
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
