import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math
from operator import add as _add
from itertools import accumulate as _acc
from itertools import compress as _compress
from itertools import repeat as _rep
from operator import le as _le, eq as _eq

_NEG = -(10 ** 9)
_T_FIRST = [None]   # time of the first get_best_schedule call
_TOTAL_WALL = 52.0  # keep the whole evaluation well under 60 s


def _build(workload):
    """Compact exact model of Workload.get_opt_seq_cost.

    The simulator's per-key lock list is always kept sorted by time, so per key
    only M (latest lock time of any op) and LW (latest write time) matter.
    A write at offset b of a txn starting at ts needs ts + b >= M + 1, a read
    needs ts + b >= LW + 1.  State array S: S[k] = M, S[nk + k] = LW.
    Equivalently start_B = max(1, max_{A before B} start_A + D[A][B]) and
    makespan = max start + len - 1 (longest path in a DAG).
    """
    keyids = {}
    raw = []
    for txn in workload.txns:
        ops = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyids:
                keyids[key] = len(keyids)
            ops.append((op_type == "w", keyids[key], pos - 1))
            L = txn_len
        raw.append((ops, L))
    nk = len(keyids)
    txns = []
    bops = []
    for ops, L in raw:
        pidx = [2 * nk]  # dummy slot holding 1 -> ts >= 1
        pa = [0]
        wl = []
        rl = []
        bpa = [L - 1]
        for (w, k, b) in ops:
            if w:
                pidx.append(k)
                wl.append((k, nk + k, b))
            else:
                pidx.append(nk + k)
                rl.append((k, b))
            pa.append(1 - b)
            bpa.append(b + 1)
        txns.append((tuple(pidx), tuple(pa), tuple(wl), tuple(rl), L))
        bops.append(tuple(bpa))
    n = len(raw)
    D = [[_NEG] * n for _ in range(n)]
    for A in range(n):
        amax = {}
        awmax = {}
        for (w, k, b) in raw[A][0]:
            if amax.get(k, _NEG) < b:
                amax[k] = b
            if w and awmax.get(k, _NEG) < b:
                awmax[k] = b
        row = D[A]
        for B in range(n):
            if A == B:
                continue
            d = _NEG
            for (w, k, b) in raw[B][0]:
                x = amax.get(k) if w else awmax.get(k)
                if x is not None:
                    v = x - b + 1
                    if v > d:
                        d = v
            row[B] = d
    return txns, nk, D, bops


def _init_state(nk):
    S = [-1] * (2 * nk + 1)
    S[2 * nk] = 1
    return S


def _cost(txns, nk, seq):
    S = _init_state(nk)
    Sg = S.__getitem__
    total = 0
    for t in seq:
        pi, pa, wl, rl, L = txns[t]
        ts = max(map(_add, map(Sg, pi), pa))
        end = ts + L - 1
        if end > total:
            total = end
        for k, k2, b in wl:
            S[k] = S[k2] = ts + b
        for k, b in rl:
            s = ts + b
            if s > S[k]:
                S[k] = s
    return total


def _forward(txns, nk, seq):
    S = _init_state(nk)
    Sg = S.__getitem__
    total = 0
    starts = []
    ap = starts.append
    for t in seq:
        pi, pa, wl, rl, L = txns[t]
        ts = max(map(_add, map(Sg, pi), pa))
        ap(ts)
        end = ts + L - 1
        if end > total:
            total = end
        for k, k2, b in wl:
            S[k] = S[k2] = ts + b
        for k, b in rl:
            s = ts + b
            if s > S[k]:
                S[k] = s
    return starts, total


def _backward(txns, bops, nk, seq):
    """tails[q] = longest path from the start of seq[q] to the makespan end.
    R[k]: max over later ops on key k of (tail - off); R[nk + k]: same over
    later writes only; R[2nk] = 0 is a dummy giving tail >= len - 1."""
    R = [_NEG] * (2 * nk + 1)
    R[2 * nk] = 0
    Rg = R.__getitem__
    n = len(seq)
    tails = [0] * n
    for q in range(n - 1, -1, -1):
        t = seq[q]
        pi, pa, wl, rl, L = txns[t]
        tl = max(map(_add, map(Rg, pi), bops[t]))
        tails[q] = tl
        for k, k2, b in wl:
            R[k] = R[k2] = tl - b
        for k, b in rl:
            v = tl - b
            if v > R[k]:
                R[k] = v
    return tails


def _greedy(txns, nk, rnd, noise):
    n = len(txns)
    S = _init_state(nk)
    Sg = S.__getitem__
    rem = list(range(n))
    seq = []
    total = 0
    while rem:
        bk = None
        best = None
        for c in rem:
            pi, pa, wl, rl, L = txns[c]
            ts = max(map(_add, map(Sg, pi), pa))
            end = ts + L - 1
            key = (end if end > total else total, end + noise * rnd.random())
            if bk is None or key < bk:
                bk = key
                best = (c, ts, end)
        c, ts, end = best
        rem.remove(c)
        seq.append(c)
        pi, pa, wl, rl, L = txns[c]
        for k, k2, b in wl:
            S[k] = S[k2] = ts + b
        for k, b in rl:
            s = ts + b
            if s > S[k]:
                S[k] = s
        if end > total:
            total = end
    return total, seq


def _reinsert_search(txns, nk, D, bops, seq, budget, rnd, mode=0, temp=0.0, ret_cur=False, pblock=0.0):
    """Repeatedly remove a random txn (or a short block of consecutive txns)
    and re-insert it at the best position.  Exact: all insertion positions are
    evaluated at once from forward start times / backward longest-path tails
    of the remaining sequence (makespan = longest path in the conflict DAG)."""
    n = len(seq)
    DT = [list(col) for col in zip(*D)]
    cur = seq[:]
    cm = _cost(txns, nk, cur)
    best = cur[:]
    bm = cm
    t0 = _time.time()
    ri = rnd.randrange
    rr = rnd.random
    it = 0
    while True:
        it += 1
        if (it & 15) == 0 and _time.time() - t0 >= budget:
            break
        k = 1
        if pblock > 0 and rr() < pblock:
            k = 2 if rr() < 0.6 else 3
        i = ri(n - k + 1)
        X = cur[i:i + k]
        s = cur[:i] + cur[i + k:]
        ns = n - k
        starts, lp = _forward(txns, nk, s)
        tails = _backward(txns, bops, nk, s)
        rtails = tails[::-1]
        rs = s[::-1]
        pres = []
        sufs = []
        for x in X:
            pre = list(_acc(map(_add, starts, map(DT[x].__getitem__, s)), max))
            pre.insert(0, 1)
            suf = list(_acc(map(_add, map(D[x].__getitem__, rs), rtails), max))
            suf.reverse()
            suf.append(_NEG)
            pres.append(pre)
            sufs.append(suf)
        vals = []
        if k == 1:
            # pre[j] >= 1 already (pre[0] = 1 and accumulate with max)
            vals = list(map(_add, pres[0], map(max, sufs[0], _rep(txns[X[0]][4] - 1))))
        else:
            Ls = [txns[x][4] - 1 for x in X]
            Din = [[D[X[a]][X[b]] for b in range(k)] for a in range(k)]
            st = [0] * k
            tl = [0] * k
            for j in range(ns + 1):
                for c in range(k):
                    v = pres[c][j]
                    if v < 1:
                        v = 1
                    for c2 in range(c):
                        u = st[c2] + Din[c2][c]
                        if u > v:
                            v = u
                    st[c] = v
                for c in range(k - 1, -1, -1):
                    v = sufs[c][j]
                    if v < Ls[c]:
                        v = Ls[c]
                    for c2 in range(c + 1, k):
                        u = Din[c][c2] + tl[c2]
                        if u > v:
                            v = u
                    tl[c] = v
                vals.append(max(map(_add, st, tl)))
        bestv = min(vals)
        if bestv < lp:
            bestv = lp
        lim = bestv + 1 if (temp > 0 and rr() < temp) else bestv
        if mode == 1:
            # prefer positions giving the moved txns the most slack
            bt = min(v for v in vals if v <= lim) if min(vals) <= lim else None
            if bt is None:
                cands = list(range(ns + 1))
            else:
                cands = [j for j in range(ns + 1) if vals[j] == bt]
        else:
            cands = [j for j in range(ns + 1) if vals[j] <= lim]
            if not cands:
                cands = list(range(ns + 1))
        j = cands[ri(len(cands))]
        newv = vals[j] if vals[j] > lp else lp
        s[j:j] = X
        cur = s
        cm = newv
        if cm < bm:
            bm = cm
            best = cur[:]
    if ret_cur:
        return bm, best, cur, cm
    return bm, best


def _neh(txns, nk, D, DT, bops, order, rnd):
    """NEH-style construction: insert txns one by one (in the given order) at
    the best position of the partial sequence (ties broken randomly)."""
    s = []
    v = 0
    for x in order:
        if not s:
            s.append(x)
            v = txns[x][4]
            continue
        starts, lp = _forward(txns, nk, s)
        tails = _backward(txns, bops, nk, s)
        pre = list(_acc(map(_add, starts, map(DT[x].__getitem__, s)), max, initial=1))
        suf = list(_acc(map(_add, map(D[x].__getitem__, reversed(s)), reversed(tails)), max))
        suf.reverse()
        suf.append(_NEG)
        vals = list(map(_add, pre, map(max, suf, _rep(txns[x][4] - 1))))
        mv = min(vals)
        lim = mv if mv > lp else lp
        cands = list(_compress(range(len(vals)), map(_le, vals, _rep(lim))))
        j = cands[rnd.randrange(len(cands))]
        s.insert(j, x)
        v = lim
    return v, s


def _gen_funcs(txns, bops):
    """Compile straight-line per-transaction probe/update functions (about
    1.5x faster than interpreting the op lists)."""
    F = []
    U = []
    B = []
    BU = []
    for t, (pi, pa, wl, rl, L) in enumerate(txns):
        terms = ", ".join("S[%d]+%d" % (p, a) for p, a in zip(pi, pa))
        upd = []
        for k, k2, b in wl:
            upd.append("    S[%d] = S[%d] = ts + %d" % (k, k2, b))
        for k, b in rl:
            upd.append("    v = ts + %d\n    if v > S[%d]: S[%d] = v" % (b, k, k))
        body = "\n".join(upd) if upd else "    pass"
        g = {}
        exec("def f(S):\n    ts = max(%s)\n%s\n    return ts\n" % (terms, body), g)
        F.append(g["f"])
        g = {}
        exec("def u(S, ts):\n%s\n" % body, g)
        U.append(g["u"])
        bterms = ", ".join("S[%d]+%d" % (p, a) for p, a in zip(pi, bops[t]))
        bupd = []
        for k, k2, b in wl:
            bupd.append("    S[%d] = S[%d] = ts - %d" % (k, k2, b))
        for k, b in rl:
            bupd.append("    v = ts - %d\n    if v > S[%d]: S[%d] = v" % (b, k, k))
        bbody = "\n".join(bupd) if bupd else "    pass"
        g = {}
        exec("def f(S):\n    ts = max(%s)\n%s\n    return ts\n" % (bterms, bbody), g)
        B.append(g["f"])
        g = {}
        exec("def u(S, ts):\n%s\n" % bbody, g)
        BU.append(g["u"])
    return F, U, B, BU


def _reinsert_search2(txns, nk, D, bops, seq, budget, rnd, mode=0, pblock=0.0, K=8, funcs=None):
    """Same search as _reinsert_search, but forward / backward passes reuse
    checkpointed states of the unchanged prefix / suffix of the sequence."""
    n = len(seq)
    t0 = _time.time()
    if funcs is None:
        funcs = _gen_funcs(txns, bops)
    FF, FU, BB, BBU = funcs
    DT = [list(col) for col in zip(*D)]
    cur = seq[:]
    cm = _cost(txns, nk, cur)
    best = cur[:]
    bm = cm
    ri = rnd.randrange
    rr = rnd.random
    nslot = 2 * nk + 1
    S0 = _init_state(nk)
    R0 = [_NEG] * nslot
    R0[2 * nk] = 0
    nck = n // K + 2
    FC = [None] * nck   # FC[c]: forward state before position c*K of cur
    BC = [None] * nck   # BC[c]: backward state of the last c*K elements of cur
    FC[0] = S0
    BC[0] = R0
    fv = 0              # cur prefix of length fv has valid starts / checkpoints
    bv = 0              # cur suffix of length bv has valid tails / checkpoints
    starts_c = []
    tails_c = []        # tails_c[r] = tail of element with suffix length r+1
    it = 0
    while True:
        it += 1
        if (it & 15) == 0 and _time.time() - t0 >= budget:
            break
        k = 1
        if pblock > 0 and rr() < pblock:
            k = 2 if rr() < 0.6 else 3
        i = ri(n - k + 1)
        X = cur[i:i + k]
        s = cur[:i] + cur[i + k:]
        ns = n - k
        # ---------------- forward over s ----------------
        lim_f = i if i < fv else fv
        c0 = lim_f // K
        p0 = c0 * K
        S = FC[c0][:]
        Sg = S.__getitem__
        starts = starts_c[:p0]
        ap = starts.append
        for q in range(p0, ns):
            if q % K == 0 and q > p0:
                FC[q // K] = S[:]
            if q < lim_f:
                ts = starts_c[q]
                FU[s[q]](S, ts)
            else:
                ts = FF[s[q]](S)
            ap(ts)
        # FC now holds checkpoints of s for all multiples of K <= ns - 1
        # ---------------- backward over s ----------------
        suf_un = n - i - k           # length of unchanged suffix
        lim_b = suf_un if suf_un < bv else bv
        c1 = lim_b // K
        r0 = c1 * K
        R = BC[c1][:]
        Rg = R.__getitem__
        rt = tails_c[:r0]            # rt[r] tail of element with suffix length r+1
        apb = rt.append
        for r in range(r0, ns):
            if r % K == 0 and r > r0:
                BC[r // K] = R[:]
            if r < lim_b:
                tl = tails_c[r]
                BBU[s[ns - 1 - r]](R, tl)
            else:
                tl = BB[s[ns - 1 - r]](R)
            apb(tl)
        lp = max(map(_add, starts, reversed(rt)))
        # ---------------- evaluate all insertion positions ----------------
        pres = []
        sufs = []
        for x in X:
            pre = list(_acc(map(_add, starts, map(DT[x].__getitem__, s)), max, initial=1))
            suf = list(_acc(map(_add, map(D[x].__getitem__, reversed(s)), rt), max))
            suf.reverse()
            suf.append(_NEG)
            pres.append(pre)
            sufs.append(suf)
        vals = []
        if k == 1:
            # pre[j] >= 1 already (pre[0] = 1 and accumulate with max)
            vals = list(map(_add, pres[0], map(max, sufs[0], _rep(txns[X[0]][4] - 1))))
        else:
            Ls = [txns[x][4] - 1 for x in X]
            Din = [[D[X[a]][X[b]] for b in range(k)] for a in range(k)]
            st = [0] * k
            tl2 = [0] * k
            for j in range(ns + 1):
                for c in range(k):
                    v = pres[c][j]
                    if v < 1:
                        v = 1
                    for c2 in range(c):
                        u = st[c2] + Din[c2][c]
                        if u > v:
                            v = u
                    st[c] = v
                for c in range(k - 1, -1, -1):
                    v = sufs[c][j]
                    if v < Ls[c]:
                        v = Ls[c]
                    for c2 in range(c + 1, k):
                        u = Din[c][c2] + tl2[c2]
                        if u > v:
                            v = u
                    tl2[c] = v
                vals.append(max(map(_add, st, tl2)))
        mv = min(vals)
        lim = mv if mv > lp else lp
        if mode == 1:
            cands = list(_compress(range(ns + 1), map(_eq, vals, _rep(mv))))
        else:
            cands = list(_compress(range(ns + 1), map(_le, vals, _rep(lim))))
        j = cands[ri(len(cands))]
        newv = vals[j] if vals[j] > lp else lp
        s[j:j] = X
        cur = s
        cm = newv
        # validity for the new cur: prefix of length j, suffix of length ns - j
        starts_c = starts
        fv = j
        tails_c = rt
        bv = ns - j
        if cm < bm:
            bm = cm
            best = cur[:]
    return bm, best


def _ils(txns, nk, D, bops, seq, budget, rnd, mode, pblock, chunk=1.0, npert=3):
    """Iterated local search: plateau-walking re-insertion search in short
    chunks, each restarted from the best schedule after a small random
    perturbation."""
    t0 = _time.time()
    n = len(seq)
    funcs = _gen_funcs(txns, bops)
    bm, bs = _reinsert_search2(txns, nk, D, bops, seq, min(chunk, budget), rnd, mode, pblock, 8, funcs)
    while True:
        rem = budget - (_time.time() - t0)
        if rem <= 0.05:
            break
        s = bs[:]
        for _ in range(npert):
            i = rnd.randrange(n)
            j = rnd.randrange(n)
            x = s.pop(i)
            s.insert(j, x)
        m, b2 = _reinsert_search2(txns, nk, D, bops, s, min(chunk, rem), rnd, mode, pblock, 8, funcs)
        if m <= bm:
            bm, bs = m, b2
    return bm, bs


def get_best_schedule(workload, num_seqs):
    """
    Exact fast cost model + iterated local search.  The local search removes a
    txn (or a short block of consecutive txns) and re-inserts it at the best
    position; all positions are evaluated at once from forward start times and
    backward longest-path tails (the makespan equals the longest path in a DAG
    whose edges are the pairwise conflict offsets).
    """
    if _T_FIRST[0] is None:
        _T_FIRST[0] = _time.time()
    rnd = random.Random(12345 + workload.num_txns)
    txns, nk, D, bops = _build(workload)
    n = len(txns)
    if n <= 3:
        import itertools
        best = None
        for p in itertools.permutations(range(n)):
            c = workload.get_opt_seq_cost(list(p))
            if best is None or c < best[0]:
                best = (c, list(p))
        return best
    nops = sum(len(t[0]) - 1 for t in txns)
    weight = nops / float(n)
    t0 = _time.time()
    best = None
    for _ in range(3):
        g = _greedy(txns, nk, rnd, 2.0)
        if best is None or g[0] < best[0]:
            best = g
    DT = [list(col) for col in zip(*D)]
    conf = [sum(v for v in D[x] if v > _NEG) + sum(v for v in DT[x] if v > _NEG) for x in range(n)]
    for it in range(20):
        order = list(range(n))
        rnd.shuffle(order)
        if it == 0:
            order.sort(key=lambda x: -conf[x])
        g = _neh(txns, nk, D, DT, bops, order, rnd)
        if g[0] < best[0]:
            best = g
        if _time.time() - t0 > 3.0:
            break
    if weight >= 10:
        budget, mode, pblock, chunk, npert = 39.0, 0, 0.3, 2.0, 4
    elif weight < 2.5:
        budget, mode, pblock, chunk, npert = 12.0, 1, 0.0, 0.15, 4
    else:
        budget, mode, pblock, chunk, npert = 0.8, 1, 0.0, 0.2, 2
    budget = budget - (_time.time() - t0)
    hard = _T_FIRST[0] + _TOTAL_WALL - _time.time()
    if budget > hard:
        budget = hard
    budget = max(0.3, budget)
    bm, bseq = _ils(txns, nk, D, bops, best[1], budget, rnd, mode, pblock, chunk, npert)
    if len(bseq) != n or len(set(bseq)) != n:
        bseq = best[1]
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
