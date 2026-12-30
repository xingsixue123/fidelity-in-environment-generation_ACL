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


def _prep(workload):
    """Encode txns as (write-constraints, read-constraints, write-updates, read-updates, len-1)."""
    keyid = {}
    T = []
    for txn in workload.txns:
        wo = []
        ro = []
        ln = 0
        for (t, k, pos, l) in txn:
            if k not in keyid:
                keyid[k] = len(keyid)
            (wo if t == 'w' else ro).append((keyid[k], pos))
            ln = l
        wo.sort(key=lambda x: x[1])
        T.append((tuple((k, p - 1) for k, p in wo), tuple((k, p - 1) for k, p in ro),
                  tuple(wo), tuple(ro), ln - 1))
    return T, len(keyid)


def _sim(T, seq, p, X, R, ms, se, limit, snaps, K, inv):
    # Exact replica of Workload.get_opt_seq_cost: per key, X = earliest slot for a
    # write (last lock + 1), R = earliest slot for a read (last write + 1).
    n = len(seq)
    for i in range(p, n):
        if i % K == 0 and i > p:
            snaps.append((X[:], R[:], ms, se))
        wc, rc, wo, ro, l1 = T[seq[i]]
        st = 1
        for k, c in wc:
            v = X[k] - c
            if v > st:
                st = v
        for k, c in rc:
            v = R[k] - c
            if v > st:
                st = v
        e = st + l1
        if e > ms:
            ms = e
        se += e
        if ms + se * inv > limit:
            return None
        for k, q in wo:
            X[k] = R[k] = st + q
        for k, q in ro:
            v = st + q
            if v > X[k]:
                X[k] = v
    return ms, se


def _full(T, nk, seq, inv, snaps, K):
    X = [_NEG] * nk
    R = [0] * nk
    snaps.append((X[:], R[:], 0, 0))
    return _sim(T, seq, 0, X, R, 0, 0, float('inf'), snaps, K, inv)


def _greedy(T, nk):
    n = len(T)
    X = [_NEG] * nk
    R = [0] * nk
    rem = list(range(n))
    seq = []
    while rem:
        bv = None
        bi = -1
        bst = 0
        for idx, t in enumerate(rem):
            wc, rc, wo, ro, l1 = T[t]
            st = 1
            for k, c in wc:
                v = X[k] - c
                if v > st:
                    st = v
            for k, c in rc:
                v = R[k] - c
                if v > st:
                    st = v
            val = (st + l1) * 100000 + st
            if bv is None or val < bv:
                bv = val
                bi = idx
                bst = st
        t = rem.pop(bi)
        seq.append(t)
        wc, rc, wo, ro, l1 = T[t]
        for k, q in wo:
            X[k] = R[k] = bst + q
        for k, q in ro:
            v = bst + q
            if v > X[k]:
                X[k] = v
    return seq


def _anneal(T, nk, seq, budget, T0, T1, K, rng):
    n = len(seq)
    tmp = []
    ms0, _ = _full(T, nk, seq, 0.0, tmp, K)
    # secondary objective: mean end time (scaled to < 1) breaks makespan plateaus
    inv = 1.0 / (n * max(ms0, 1))
    snaps = []
    cur = list(seq)
    ms, se = _full(T, nk, cur, inv, snaps, K)
    cc = ms + se * inv
    best = list(cur)
    bms = ms
    if n < 3:
        return bms, best
    t0 = _time.time()
    it = 0
    Tt = T0
    rr = rng.random
    ri = rng.randrange
    log = _math.log
    while True:
        if (it & 127) == 0:
            fr = (_time.time() - t0) / budget
            if fr >= 1:
                break
            Tt = T0 * (T1 / T0) ** fr
        it += 1
        i = ri(n)
        j = ri(n)
        if i == j:
            continue
        c = cur[:]
        x = c.pop(i)
        c.insert(j, x)
        lo = i if i < j else j
        b = lo // K
        X, R, m0, s0 = snaps[b]
        limit = cc - Tt * log(1.0 - rr())
        ns = []
        res = _sim(T, c, b * K, X[:], R[:], m0, s0, limit, ns, K, inv)
        if res is None:
            continue
        cur = c
        cc = res[0] + res[1] * inv
        snaps[b + 1:] = ns
        if res[0] < bms:
            bms = res[0]
            best = c[:]
    return bms, best


def _dmatrix(workload):
    """D[u][v]: minimum start offset of v after u when u precedes v (None = no conflict)."""
    n = workload.num_txns
    acc = []
    for txn in workload.txns:
        d = {}
        for (t, k, pos, l) in txn:
            d.setdefault(k, []).append((t == 'w', pos))
        acc.append(d)
    col = [[_NEG] * n for _ in range(n)]  # col[v][u] = D[u][v]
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
    cm = [max(c) for c in col]
    L1 = [(workload.txns[v][0][3] - 1) if workload.txns[v] else 0 for v in range(n)]
    return col, cm, L1


def _simD(col, cm, L1, c, lo, S, PM, MSP, SEP, limit, inv, n):
    # start_v = max(1, max_{u before v} start_u + D[u][v]); scan back until the
    # prefix-max of starts can no longer bind.
    S = S[:lo]
    PM = PM[:lo]
    MSP = MSP[:lo]
    SEP = SEP[:lo]
    if lo:
        pm = PM[-1]
        ms = MSP[-1]
        se = SEP[-1]
    else:
        pm = _NEG
        ms = 0
        se = 0
    for i in range(lo, n):
        v = c[i]
        cv = col[v]
        m = cm[v]
        st = 1
        j = i - 1
        while j >= 0:
            if PM[j] + m <= st:
                break
            x = S[j] + cv[c[j]]
            if x > st:
                st = x
            j -= 1
        S.append(st)
        if st > pm:
            pm = st
        PM.append(pm)
        e = st + L1[v]
        if e > ms:
            ms = e
        se += e
        if ms + se * inv > limit:
            return None
        MSP.append(ms)
        SEP.append(se)
    return S, PM, MSP, SEP


def _annealD(D, seq, budget, T0, T1, rng):
    col, cm, L1 = D
    n = len(seq)
    inf = float('inf')
    r = _simD(col, cm, L1, seq, 0, [], [], [], [], inf, 0.0, n)
    inv = 1.0 / (n * max(r[2][-1], 1))
    cur = list(seq)
    S, PM, MSP, SEP = _simD(col, cm, L1, cur, 0, [], [], [], [], inf, inv, n)
    cc = MSP[-1] + SEP[-1] * inv
    best = cur[:]
    bms = MSP[-1]
    if n < 3:
        return bms, best
    t0 = _time.time()
    it = 0
    Tt = T0
    rr = rng.random
    ri = rng.randrange
    log = _math.log
    while True:
        if (it & 127) == 0:
            fr = (_time.time() - t0) / budget
            if fr >= 1:
                break
            Tt = T0 * (T1 / T0) ** fr
        it += 1
        i = ri(n)
        j = ri(n)
        if i == j:
            continue
        c = cur[:]
        x = c.pop(i)
        c.insert(j, x)
        lo = i if i < j else j
        limit = cc - Tt * log(1.0 - rr())
        res = _simD(col, cm, L1, c, lo, S, PM, MSP, SEP, limit, inv, n)
        if res is None:
            continue
        cur = c
        S, PM, MSP, SEP = res
        cc = MSP[-1] + SEP[-1] * inv
        if MSP[-1] < bms:
            bms = MSP[-1]
            best = c[:]
    return bms, best


def _cut_forward(col, cm, c, lo, S, PM, n):
    pm = PM[lo - 1] if lo else _NEG
    for i in range(lo, n):
        v = c[i]
        cv = col[v]
        m = cm[v]
        st = 1
        j = i - 1
        while j >= 0:
            if PM[j] + m <= st:
                break
            x = S[j] + cv[c[j]]
            if x > st:
                st = x
            j -= 1
        S[i] = st
        if st > pm:
            pm = st
        PM[i] = pm


def _cut_backward(row, rm, L1, c, hi, Q, QM, n):
    # Q[p]: longest path from the start of txn at p to the makespan (tail length)
    qm = QM[hi + 1] if hi + 1 < n else _NEG
    for i in range(hi, -1, -1):
        v = c[i]
        rv = row[v]
        m = rm[v]
        q = L1[v]
        w = i + 1
        while w < n:
            if QM[w] + m <= q:
                break
            x = Q[w] + rv[c[w]]
            if x > q:
                q = x
            w += 1
        Q[i] = q
        if q > qm:
            qm = q
        QM[i] = qm


def _anneal_cut(D, seq, budget, T0, T1, rng):
    """SA on pure makespan. A move only changes positions lo..hi: heads (starts) before lo
    and tails after hi are unchanged, so a move is feasible w.r.t. the acceptance threshold
    iff every path through the changed region (region ends + region->suffix edges) fits."""
    col, cm, L1 = D
    n = len(seq)
    row = [[col[v][u] for v in range(n)] for u in range(n)]
    rm = [max(r) for r in row]
    RMAX = max(rm)
    cur = list(seq)
    S = [0] * n
    PM = [0] * n
    Q = [0] * n
    QM = [0] * n
    _cut_forward(col, cm, cur, 0, S, PM, n)
    _cut_backward(row, rm, L1, cur, n - 1, Q, QM, n)
    cc = max(S[p] + L1[cur[p]] for p in range(n))
    best = cur[:]
    bms = cc
    if n < 3:
        return bms, best
    t0 = _time.time()
    it = 0
    Tt = T0
    rr = rng.random
    ri = rng.randrange
    log = _math.log
    Sr = [0] * n
    PMr = [0] * n
    while True:
        if (it & 127) == 0:
            fr = (_time.time() - t0) / budget
            if fr >= 1:
                break
            Tt = T0 * (T1 / T0) ** fr
        it += 1
        i = ri(n)
        j = ri(n)
        if i == j:
            continue
        c = cur[:]
        x = c.pop(i)
        c.insert(j, x)
        if i < j:
            lo = i
            hi = j
        else:
            lo = j
            hi = i
        limit = cc - Tt * log(1.0 - rr())
        pm = PM[lo - 1] if lo else _NEG
        ok = True
        for p in range(lo, hi + 1):
            v = c[p]
            cv = col[v]
            m = cm[v]
            st = 1
            jj = p - 1
            while jj >= lo:
                if PMr[jj] + m <= st:
                    break
                y = Sr[jj] + cv[c[jj]]
                if y > st:
                    st = y
                jj -= 1
            else:
                while jj >= 0:
                    if PM[jj] + m <= st:
                        break
                    y = S[jj] + cv[c[jj]]
                    if y > st:
                        st = y
                    jj -= 1
            if st + L1[v] > limit:
                ok = False
                break
            Sr[p] = st
            if st > pm:
                pm = st
            PMr[p] = pm
        if not ok:
            continue
        if hi + 1 < n:
            qm0 = QM[hi + 1]
            for p in range(hi, lo - 1, -1):
                if PMr[p] + RMAX + qm0 <= limit:
                    break
                u = c[p]
                lim = limit - Sr[p]
                mu = rm[u]
                if mu + qm0 <= lim:
                    continue
                ru = row[u]
                w = hi + 1
                while w < n:
                    if QM[w] + mu <= lim:
                        break
                    if ru[c[w]] + Q[w] > lim:
                        ok = False
                        break
                    w += 1
                if not ok:
                    break
            if not ok:
                continue
        cur = c
        _cut_forward(col, cm, cur, lo, S, PM, n)
        _cut_backward(row, rm, L1, cur, hi, Q, QM, n)
        cc = max(S[p] + L1[cur[p]] for p in range(n))
        if cc < bms:
            bms = cc
            best = cur[:]
    return bms, best


def _pick_evaluator(T, nk, D, seq):
    """Time both exact evaluators on the same sequence; return True if the D-matrix one is faster."""
    col, cm, L1 = D
    n = len(seq)
    reps = 20
    t0 = _time.time()
    for _ in range(reps):
        _simD(col, cm, L1, seq, 0, [], [], [], [], float('inf'), 0.0, n)
    td = _time.time() - t0
    t0 = _time.time()
    for _ in range(reps):
        _full(T, nk, seq, 0.0, [], 4)
    tk = _time.time() - t0
    return td < tk


def _run_from(T, X, R, seq, p, ms, se, inv, limit):
    """Exact key-state simulation of seq[p:] from (X, R, ms, se); returns (cost, ms, se) or None if cost > limit."""
    for i in range(p, len(seq)):
        wc, rc, wo, ro, l1 = T[seq[i]]
        st = 1
        for k, c in wc:
            v = X[k] - c
            if v > st:
                st = v
        for k, c in rc:
            v = R[k] - c
            if v > st:
                st = v
        e = st + l1
        if e > ms:
            ms = e
        se += e
        if ms + se * inv > limit:
            return None
        for k, q in wo:
            X[k] = R[k] = st + q
        for k, q in ro:
            v = st + q
            if v > X[k]:
                X[k] = v
    return ms + se * inv, ms, se


def _prefix_states(T, nk, seq):
    X = [_NEG] * nk
    R = [0] * nk
    ms = 0
    se = 0
    out = [(X[:], R[:], ms, se)]
    for t in seq:
        wc, rc, wo, ro, l1 = T[t]
        st = 1
        for k, c in wc:
            v = X[k] - c
            if v > st:
                st = v
        for k, c in rc:
            v = R[k] - c
            if v > st:
                st = v
        e = st + l1
        if e > ms:
            ms = e
        se += e
        for k, q in wo:
            X[k] = R[k] = st + q
        for k, q in ro:
            v = st + q
            if v > X[k]:
                X[k] = v
        out.append((X[:], R[:], ms, se))
    return out


def _best_insert(T, nk, c, t, inv, rng):
    """Insert t into c at the position minimising cost (exact, with branch-and-bound abort)."""
    states = _prefix_states(T, nk, c)
    mm = len(c)
    bv = float('inf')
    bp = 0
    order = list(range(mm + 1))
    rng.shuffle(order)
    tl = [t]
    for p in order:
        X, R, ms, se = states[p]
        X = X[:]
        R = R[:]
        r = _run_from(T, X, R, tl, 0, ms, se, inv, bv)
        if r is None:
            continue
        if p < mm:
            r = _run_from(T, X, R, c, p, r[1], r[2], inv, bv)
            if r is None:
                continue
        if r[0] < bv:
            bv = r[0]
            bp = p
    c.insert(bp, t)
    return bv


def _ruin_recreate(T, nk, seq, budget, rng, kmin=8, kmax=32, TT=0.01):
    """Large neighbourhood search: remove k related txns (sharing keys), re-insert each at its best position."""
    n = len(seq)
    inf = float('inf')
    keysets = [set(k for k, c in wc) | set(k for k, c in rc) for (wc, rc, wo, ro, l1) in T]
    r = _run_from(T, [_NEG] * nk, [0] * nk, seq, 0, 0, 0, 0.0, inf)
    inv = 1.0 / (n * max(r[1], 1))
    cc, cms, _ = _run_from(T, [_NEG] * nk, [0] * nk, seq, 0, 0, 0, inv, inf)
    cur = list(seq)
    best = list(cur)
    bms = cms
    if n < 3:
        return bms, best
    t0 = _time.time()
    while _time.time() - t0 < budget:
        hi_k = max(2, min(kmax, n - 1))
        lo_k = max(1, min(kmin, hi_k))
        k = lo_k + rng.randrange(hi_k - lo_k + 1)
        rem = [cur[rng.randrange(n)]]
        rs = set(rem)
        tries = 0
        while len(rem) < k and tries < 1000:
            tries += 1
            t = cur[rng.randrange(n)]
            if t in rs:
                continue
            if keysets[t] & keysets[rem[rng.randrange(len(rem))]] or rng.random() < 0.1:
                rem.append(t)
                rs.add(t)
        c = [x for x in cur if x not in rs]
        rng.shuffle(rem)
        v = inf
        for t in rem:
            v = _best_insert(T, nk, c, t, inv, rng)
        if v <= cc - TT * _math.log(1.0 - rng.random()):
            cc, cms, _ = _run_from(T, [_NEG] * nk, [0] * nk, c, 0, 0, 0, inv, inf)
            cur = c
            if cms < bms:
                bms = cms
                best = c[:]
    return bms, best


def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders (insertion moves) on an exact,
    incremental re-implementation of the makespan model, started from a
    greedy earliest-finish construction.
    """
    n = workload.num_txns
    T, nk = _prep(workload)
    k = _CALLS[0]
    _CALLS[0] += 1
    if _T_START[0] is None:
        _T_START[0] = _time.time()
    remaining = _TOTAL_BUDGET - (_time.time() - _T_START[0])
    share = _SHARES[k] if k < len(_SHARES) else 1.0
    budget = max(1.0, remaining * share)
    t0 = _time.time()
    seq = _greedy(T, nk)
    rng = random.Random(12345 + k)
    D = _dmatrix(workload)
    col = D[0]
    dense = sum(1 for v in range(n) for u in range(n) if u != v and col[v][u] > _NEG) / max(1.0, n * (n - 1.0))
    left = budget - (_time.time() - t0)
    if dense < 0.6:
        # sparse conflict graph: large-neighbourhood search works best
        bms, best = _ruin_recreate(T, nk, seq, max(0.5, left), rng)
    elif _pick_evaluator(T, nk, D, seq):
        bms, best = _anneal_cut(D, seq, max(0.5, left), 0.5, 0.05, rng)
    else:
        bms, best = _anneal(T, nk, seq, max(0.5, left), 0.5, 0.05, 4, rng)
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
