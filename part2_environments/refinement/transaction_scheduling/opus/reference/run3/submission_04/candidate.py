import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math
from operator import add as _add
from itertools import accumulate as _acc

_NEG = -(10 ** 9)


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
            pre = pres[0]
            suf = sufs[0]
            Lx = txns[X[0]][4] - 1
            for j in range(ns + 1):
                sx = pre[j]
                if sx < 1:
                    sx = 1
                tx = suf[j]
                if tx < Lx:
                    tx = Lx
                vals.append(sx + tx)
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


def _num_workers():
    try:
        import os
        try:
            c = len(os.sched_getaffinity(0))
        except Exception:
            c = os.cpu_count() or 1
        return max(1, min(8, c))
    except Exception:
        return 1


def _coop_search(txns, nk, D, bops, seq, budget, mode, nw, seed, pblock=0.0):
    """Cooperative parallel search: nw forked workers run the re-insertion
    search in short rounds, each round restarting from the global best."""
    import multiprocessing as mp
    ctx = mp.get_context("fork")
    t_end = _time.time() + budget
    workers = []
    try:
        for w in range(nw):
            a, b = ctx.Pipe()

            def target(conn=b, wseed=seed * 7919 + 104729 * (w + 1)):
                rnd = random.Random(wseed)
                cur = None
                try:
                    while True:
                        msg = conn.recv()
                        if msg is None:
                            break
                        s, dur = msg
                        if s is not None or cur is None:
                            cur = s
                        bm, bs, cur, cm = _reinsert_search(txns, nk, D, bops, cur, dur, rnd, mode, 0.0, True, pblock)
                        conn.send((bm, bs))
                except Exception:
                    pass
                try:
                    conn.close()
                except Exception:
                    pass

            p = ctx.Process(target=target)
            p.daemon = True
            p.start()
            workers.append((p, a))
        best_m = _cost(txns, nk, seq)
        best_s = seq[:]
        alive = list(workers)
        first = True
        sent_m = best_m
        while alive:
            rem = t_end - _time.time()
            if rem < 0.3:
                break
            dur = min(2.0, rem - 0.15)
            for p, a in alive:
                # restart everyone from the global best only when it improved
                a.send((best_s if (first or best_m < sent_m) else None, dur))
            sent_m = best_m
            first = False
            still = []
            for p, a in alive:
                try:
                    if a.poll(dur + 3.0):
                        m, s = a.recv()
                        if len(s) == len(seq) and m < best_m:
                            best_m, best_s = m, s
                        still.append((p, a))
                except Exception:
                    pass
            alive = still
        return best_m, best_s
    finally:
        for p, a in workers:
            try:
                a.send(None)
            except Exception:
                pass
        for p, a in workers:
            try:
                p.join(0.2)
                if p.is_alive():
                    p.terminate()
            except Exception:
                pass


def get_best_schedule(workload, num_seqs):
    """
    Exact fast cost model + local search: repeatedly remove a txn and re-insert
    it at the best position.  All positions are evaluated at once from forward
    start times and backward longest-path tails (the makespan equals the
    longest path in a DAG whose edges are the pairwise conflict offsets).
    Uses cooperative parallel workers when several CPUs are available.
    """
    rnd = random.Random(12345 + workload.num_txns)
    txns, nk, D, bops = _build(workload)
    n = len(txns)
    if n <= 2:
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
    for _ in range(10):
        g = _greedy(txns, nk, rnd, 2.0)
        if best is None or g[0] < best[0]:
            best = g
    if weight >= 10:
        budget, mode, pblock = 32.0, 0, 0.3
    elif weight < 2.5:
        budget, mode, pblock = 10.0, 1, 0.0
    else:
        budget, mode, pblock = 3.0, 1, 0.0
    budget -= _time.time() - t0
    budget = max(0.5, budget)
    res = None
    nw = _num_workers()
    if nw > 1:
        try:
            res = _coop_search(txns, nk, D, bops, best[1], budget, mode, nw, n, pblock)
        except Exception:
            res = None
    if res is None:
        budget = max(0.5, budget - (_time.time() - t0))
        res = _reinsert_search(txns, nk, D, bops, best[1], budget, rnd, mode, 0.0, False, pblock)
    bm, bseq = res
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
