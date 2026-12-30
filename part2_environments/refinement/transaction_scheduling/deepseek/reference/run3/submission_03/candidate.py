import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import math
import time


def _canonicalize(txns):
    n = len(txns)
    txn_ops = []
    for t in txns:
        ops = [(1 if op[0] == "w" else 0, op[1], op[2], op[3]) for op in t]
        ops.sort(key=lambda x: x[2])
        txn_ops.append(ops)
    key_txn = {}
    for ti, ops in enumerate(txn_ops):
        for isw, key, pos, ln in ops:
            d = key_txn.get(key)
            if d is None:
                d = {}
                key_txn[key] = d
            d.setdefault(ti, []).append((isw, pos))
    keys = list(key_txn.keys())
    raw = {}
    for k in keys:
        pats = [tuple(sorted(pl)) for pl in key_txn[k].values()]
        pats.sort()
        raw[k] = tuple(pats)
    uniq = sorted(set(raw.values()))
    mp = {v: i for i, v in enumerate(uniq)}
    kc = {k: mp[v] for k, v in raw.items()}
    txc = [0] * n
    for _ in range(60):
        tsigs = []
        for ops in txn_ops:
            ln = ops[0][3] if ops else 0
            tsigs.append((ln, tuple((isw, pos, kc[key]) for isw, key, pos, _ln in ops)))
        uniq = sorted(set(tsigs))
        mp = {v: i for i, v in enumerate(uniq)}
        ntxc = [mp[s] for s in tsigs]
        ksigs = []
        for k in keys:
            items = [(ntxc[ti], tuple(sorted(pl))) for ti, pl in key_txn[k].items()]
            items.sort()
            ksigs.append((k, tuple(items)))
        uniq2 = sorted(set(s for _k, s in ksigs))
        mp2 = {v: i for i, v in enumerate(uniq2)}
        nkc = {k: mp2[s] for k, s in ksigs}
        if ntxc == txc and nkc == kc:
            txc, kc = ntxc, nkc
            break
        txc, kc = ntxc, nkc
    order = sorted(
        range(n),
        key=lambda i: (
            txc[i],
            tuple((isw, pos, kc[key]) for isw, key, pos, _ln in txn_ops[i]),
        ),
    )
    key_order = sorted(
        keys,
        key=lambda k: (
            kc[k],
            tuple(sorted((txc[ti], tuple(sorted(pl))) for ti, pl in key_txn[k].items())),
        ),
    )
    kmap = {k: i for i, k in enumerate(key_order)}
    canon_ops = []
    for ti in order:
        ops = [(isw, kmap[key], pos, ln) for isw, key, pos, ln in txn_ops[ti]]
        canon_ops.append(ops)
    return canon_ops, order


def _build_problem(canon_ops):
    n = len(canon_ops)
    lens = [ops[0][3] if ops else 0 for ops in canon_ops]
    key_txns = {}
    for ti, ops in enumerate(canon_ops):
        for isw, key, pos, ln in ops:
            s = key_txns.get(key)
            if s is None:
                s = set()
                key_txns[key] = s
            s.add(ti)
    remap = {}
    for k, s in key_txns.items():
        if len(s) > 1:
            remap[k] = len(remap)
    K = len(remap)
    comp = []
    for ops in canon_ops:
        arr = []
        for isw, key, pos, ln in ops:
            kk = remap.get(key)
            if kk is not None:
                arr.append((isw, kk, pos))
        comp.append(arr)
    key_info = {}
    for ti, ops in enumerate(comp):
        for isw, kk, pos in ops:
            d = key_info.get(kk)
            if d is None:
                d = {}
                key_info[kk] = d
            d[ti] = d.get(ti, 0) | isw
    conf = set()
    for kk, d in key_info.items():
        items = list(d.items())
        L = len(items)
        for a in range(L):
            ti, wi = items[a]
            for b in range(a + 1, L):
                tj, wj = items[b]
                if wi or wj:
                    conf.add((ti, tj) if ti < tj else (tj, ti))
    total_pairs = n * (n - 1) // 2 if n > 1 else 1
    density = len(conf) / total_pairs if total_pairs else 0.0
    return n, K, lens, comp, density


def _numpy_search(n, K, lens, comp, seconds, B=128, seed=1, hinge=False, T=20.0, alpha=0.05):
    import numpy as np

    if n <= 1:
        return list(range(n))
    maxlen = max(lens) if lens else 0
    if n * maxlen < 15000:
        dt = np.int16
        NEG = -30000
    else:
        dt = np.int32
        NEG = -1000000000
    Wm = np.full((n, n), NEG, dtype=dt)
    np.fill_diagonal(Wm, 0)
    key_ops = {}
    for ti, ops in enumerate(comp):
        for isw, kk, pos in ops:
            key_ops.setdefault(kk, []).append((ti, isw, pos))
    for kk, ops in key_ops.items():
        L = len(ops)
        for a in range(L):
            i, wi, pi = ops[a]
            for b in range(L):
                if a == b:
                    continue
                j, wj, pj = ops[b]
                if i == j:
                    continue
                if wi or wj:
                    v = pi - pj + 1
                    if v > Wm[i, j]:
                        Wm[i, j] = v
    Wflat = np.ascontiguousarray(Wm.ravel())
    lens_np = np.array(lens, dtype=np.int32)
    rng = np.random.default_rng(seed)
    pyrng = random.Random(seed)
    seq = rng.permutation(n).astype(np.int32)

    def eval_batch(P):
        Bp = P.shape[0]
        t = np.zeros((Bp, n), dtype=np.int32)
        t[:, 0] = 1
        Pn = P * n
        for k in range(1, n):
            cur = P[:, k]
            w = Wflat[Pn[:, :k] + cur[:, None]]
            mx = (t[:, :k] + w).max(axis=1)
            np.maximum(mx, 1, out=mx)
            t[:, k] = mx
        mk = (t + lens_np[P] - 1).max(axis=1)
        if hinge:
            exc = np.maximum(t - T, 0).sum(axis=1)
            score = mk + alpha * exc
        else:
            score = mk
        return mk, score

    mk0, sc0 = eval_batch(seq[None, :])
    cur_mk = int(mk0[0])
    cur_sc = float(sc0[0])
    best = cur_mk
    bestseq = seq.copy()
    Krow = np.arange(n, dtype=np.int32)[None, :]
    rows = np.arange(B)
    t_start = time.time()
    deadline = t_start + seconds
    while True:
        now = time.time()
        if now >= deadline:
            break
        frac = (now - t_start) / seconds
        temp = 2.0 * ((0.02 / 2.0) ** frac)
        cand = np.tile(seq, (B, 1))
        typ = rng.random(B)
        ii = rng.integers(0, n, size=B, dtype=np.int32)
        jj = rng.integers(0, n, size=B, dtype=np.int32)
        m1 = typ < 0.45
        if m1.any():
            r = rows[m1]
            a = ii[m1]
            b = jj[m1]
            tmp = cand[r, a].copy()
            cand[r, a] = cand[r, b]
            cand[r, b] = tmp
        m2 = (typ >= 0.45) & (typ < 0.80)
        if m2.any():
            I = ii[m2][:, None]
            J = jj[m2][:, None]
            order = np.where(
                I < J,
                np.where((Krow >= I) & (Krow < J), Krow + 1, np.where(Krow == J, I, Krow)),
                np.where(
                    I > J,
                    np.where((Krow > J) & (Krow <= I), Krow - 1, np.where(Krow == J, I, Krow)),
                    Krow,
                ),
            )
            cand[m2] = np.take_along_axis(cand[m2], order.astype(np.intp), axis=1)
        m3 = (typ >= 0.80) & (typ < 0.94)
        if m3.any():
            I = ii[m3][:, None]
            J = jj[m3][:, None]
            lo = np.minimum(I, J)
            hi = np.maximum(I, J)
            order = np.where((Krow >= lo) & (Krow <= hi), lo + hi - Krow, Krow)
            cand[m3] = np.take_along_axis(cand[m3], order.astype(np.intp), axis=1)
        m4 = typ >= 0.94
        if m4.any():
            r = rows[m4]
            a = ii[m4]
            b = jj[m4]
            tmp = cand[r, a].copy()
            cand[r, a] = cand[r, b]
            cand[r, b] = tmp
            cntm = int(m4.sum())
            i2 = rng.integers(0, n, size=cntm, dtype=np.int32)
            j2 = rng.integers(0, n, size=cntm, dtype=np.int32)
            tmp = cand[r, i2].copy()
            cand[r, i2] = cand[r, j2]
            cand[r, j2] = tmp
        mk, score = eval_batch(cand)
        # always retain the best valid candidate seen in the batch
        mi = int(mk.argmin())
        if int(mk[mi]) < best:
            best = int(mk[mi])
            bestseq = cand[mi].copy()
        if hinge:
            si = int(score.argmin())
            mn = float(score[si])
            if mn <= cur_sc or pyrng.random() < math.exp((cur_sc - mn) / max(temp, 1e-9)):
                seq = cand[si].copy()
                cur_sc = mn
                cur_mk = int(mk[si])
        else:
            mn = int(mk[mi])
            if mn <= cur_mk:
                seq = cand[mi].copy()
                cur_mk = mn
                cur_sc = float(mn)
            elif pyrng.random() < math.exp((cur_mk - mn) / max(temp, 1e-9)):
                seq = cand[mi].copy()
                cur_mk = mn
                cur_sc = float(mn)
    return list(map(int, bestseq))


def _py_search(n, lens, comp, seconds, seed=1):
    K = 0
    for ops in comp:
        for _a, k, _p in ops:
            if k + 1 > K:
                K = k + 1
    comp_t = [tuple(ops) for ops in comp]

    def cost(seq):
        M = [0] * K
        W = [0] * K
        Lt = [0] * K
        total = 0
        for idx in seq:
            s = 1
            for isw, key, pos in comp_t[idx]:
                m = M[key]
                if m:
                    if isw or Lt[key]:
                        req = m - pos + 2
                    elif W[key]:
                        req = W[key] - pos + 2
                    else:
                        req = 1
                    if req > s:
                        s = req
            end = s + lens[idx] - 1
            if end > total:
                total = end
            for isw, key, pos in comp_t[idx]:
                t = s + pos - 1
                if t > M[key]:
                    M[key] = t
                    Lt[key] = isw
                elif t == M[key]:
                    Lt[key] = isw
                if isw and t > W[key]:
                    W[key] = t
        return total

    if n <= 1:
        return list(range(n))
    rng = random.Random(seed)
    seq = list(range(n))
    rng.shuffle(seq)
    cur = cost(seq)
    best = cur
    bestseq = seq[:]
    t0 = time.time()
    deadline = t0 + seconds
    it = 0
    temp = 2.0
    while True:
        if (it & 63) == 0:
            now = time.time()
            if now >= deadline:
                break
            frac = (now - t0) / seconds
            temp = max(0.02, 5.0 * (0.004 ** frac))
        it += 1
        new = seq[:]
        r = rng.random()
        if r < 0.45:
            i = rng.randrange(n)
            j = rng.randrange(n)
            new[i], new[j] = new[j], new[i]
        elif r < 0.80:
            i = rng.randrange(n)
            j = rng.randrange(n)
            x = new.pop(i)
            new.insert(j, x)
        elif r < 0.94:
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i > j:
                i, j = j, i
            new[i:j + 1] = reversed(new[i:j + 1])
        else:
            bl = 2 + rng.randrange(2)
            if bl < n:
                i = rng.randrange(n - bl + 1)
                j = rng.randrange(n - bl + 1)
                if i != j:
                    block = new[i:i + bl]
                    del new[i:i + bl]
                    if i < j:
                        j -= bl
                    new[j:j] = block
        v = cost(new)
        if v <= cur or rng.random() < math.exp((cur - v) / temp):
            seq = new
            cur = v
            if v < best:
                best = v
                bestseq = new[:]
    return bestseq


def get_best_schedule(workload, num_seqs):
    """
    Get optimal schedule using adaptive batch search over canonicalized input.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    txns = workload.txns
    n = len(txns)
    if n <= 1:
        seq = list(range(n))
        return workload.get_opt_seq_cost(seq), seq
    try:
        canon_ops, order = _canonicalize(txns)
    except Exception:
        order = list(range(n))
        canon_ops = [[(1 if op[0] == "w" else 0, op[1], op[2], op[3]) for op in t] for t in txns]
    n2, K, lens, comp, density = _build_problem(canon_ops)
    total_ops = sum(len(t) for t in txns)
    hinge = False
    if density >= 0.6:
        budget = 30.0
        B = 128
        seed = 3
    elif total_ops < 300:
        budget = 18.0
        B = 64
        seed = 16
        hinge = True
    else:
        budget = 5.0
        B = 64
        seed = 1
    maxlen = max(lens) if lens else 1
    T = float(2 * maxlen + 2)
    canon_seq = None
    try:
        canon_seq = _numpy_search(
            n2, K, lens, comp, budget, B=B, seed=seed,
            hinge=hinge, T=T, alpha=0.05,
        )
    except Exception:
        canon_seq = None
    if canon_seq is None:
        canon_seq = _py_search(n2, lens, comp, budget, seed=seed)
    schedule = [order[i] for i in canon_seq]
    return workload.get_opt_seq_cost(schedule), schedule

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
