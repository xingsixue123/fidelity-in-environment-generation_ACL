import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math

TOTAL_BUDGET = 565.0          # seconds of search across all three workloads
_SHARES = [0.65, 0.05, 0.30]   # share of budget per call (calls happen in order W1, W2, W3)
_STATE = {"calls": 0, "t0": None}
ALPHA = 0.02
T_START = 1.0
T_END = 0.05
NPROC = 16
SCREEN_K = 3
LOCAL_P = 0.5
LOCAL_D = 10
FIRST_FRAC = 0.5
N_REHEAT = 3
T_REHEAT = 0.4


def _prep(workload):
    # keys touched by a single txn, or never written, can never create a conflict
    users = {}
    written = set()
    for i, txn in enumerate(workload.txns):
        for (t, k, pos, l) in txn:
            users.setdefault(k, set()).add(i)
            if t == 'w':
                written.add(k)
    keep = set(k for k in users if len(users[k]) > 1 and k in written)
    keymap = {}
    T = []
    for txn in workload.txns:
        rd = []
        wr = []
        L = 0
        for (t, k, pos, l) in txn:
            L = l
            if k not in keep:
                continue
            if k not in keymap:
                keymap[k] = len(keymap)
            (wr if t == 'w' else rd).append((keymap[k], pos))
        T.append((tuple((k, 2 - p) for k, p in rd), tuple((k, 2 - p) for k, p in wr),
                  tuple((k, p - 1) for k, p in rd), tuple((k, p - 1) for k, p in wr), L - 1))
    return T, max(1, len(keymap))


def _sim(T, W, M, best, tot, seq, lo):
    for idx in range(lo, len(seq)):
        rc, wc, ro, wo, L = T[seq[idx]]
        s = 1
        for k, c in rc:
            v = W[k] + c
            if v > s:
                s = v
        for k, c in wc:
            v = M[k] + c
            if v > s:
                s = v
        for k, o in ro:
            t = s + o
            if t > M[k]:
                M[k] = t
        for k, o in wo:
            t = s + o
            W[k] = t
            if t > M[k]:
                M[k] = t
        e = s + L
        tot += e
        if e > best:
            best = e
    return best, tot


def _run_from(T, W, M, best, tot, seq, lo, alpha, bound):
    best, tot = _sim(T, W, M, best, tot, seq, lo)
    return best + alpha * tot, best


def _build_states(T, nk, seq, states, E, lo):
    if lo == 0:
        W = [-1] * nk
        M = [-1] * nk
        b = 0
        tot = 0
    else:
        W, M, b, tot = states[lo]
        W = W[:]
        M = M[:]
    for idx in range(lo, len(seq)):
        states[idx] = (W[:], M[:], b, tot)
        rc, wc, ro, wo, L = T[seq[idx]]
        s = 1
        for k, c in rc:
            v = W[k] + c
            if v > s:
                s = v
        for k, c in wc:
            v = M[k] + c
            if v > s:
                s = v
        for k, o in ro:
            t = s + o
            if t > M[k]:
                M[k] = t
        for k, o in wo:
            t = s + o
            W[k] = t
            if t > M[k]:
                M[k] = t
        e = s + L
        E[idx] = e
        tot += e
        if e > b:
            b = e
    return b, tot


def _suffix(E, sufT, sufM):
    st = 0
    sm = 0
    for i in range(len(E) - 1, -1, -1):
        e = E[i]
        st += e
        if e > sm:
            sm = e
        sufT[i] = st
        sufM[i] = sm


def _screen(T, states, E, sufT, sufM, seq, lo, hi, alpha, K):
    # Simulate the modified window exactly; once the shift w.r.t. the old schedule has been
    # constant for K consecutive txns, estimate the rest as the old suffix shifted by that amount.
    W, M, best, tot = states[lo]
    W = W[:]
    M = M[:]
    n = len(seq)
    prevd = None
    eq = 0
    for idx in range(lo, n):
        rc, wc, ro, wo, L = T[seq[idx]]
        s = 1
        for k, c in rc:
            v = W[k] + c
            if v > s:
                s = v
        for k, c in wc:
            v = M[k] + c
            if v > s:
                s = v
        for k, o in ro:
            t = s + o
            if t > M[k]:
                M[k] = t
        for k, o in wo:
            t = s + o
            W[k] = t
            if t > M[k]:
                M[k] = t
        e = s + L
        tot += e
        if e > best:
            best = e
        if idx > hi:
            d = e - E[idx]
            if d == prevd:
                eq += 1
            else:
                eq = 1
                prevd = d
            if eq >= K:
                j = idx + 1
                sm = sufM[j] + d
                return (best if best > sm else sm) + alpha * (tot + sufT[j] + d * (n - j))
    return best + alpha * tot


def _greedy(T, nk, n, rng):
    rem = list(range(n))
    start = rng.randrange(n)
    seq = [start]
    rem.remove(start)
    while rem:
        best = None
        for t in rem:
            c, _ = _run_from(T, [-1] * nk, [-1] * nk, 0, 0, seq + [t], 0, 0.001, 1e18)
            key = (c, rng.random())
            if best is None or key < best[0]:
                best = (key, t)
        seq.append(best[1])
        rem.remove(best[1])
    return seq


def _sa(T, nk, seq, tl, rng, T0, T1, alpha):
    n = len(seq)
    states = [None] * n
    E = [0] * n
    sufT = [0] * (n + 1)
    sufM = [0] * (n + 1)
    b, tot = _build_states(T, nk, seq, states, E, 0)
    _suffix(E, sufT, sufM)
    cur = b + alpha * tot
    best = b
    bs = seq[:]
    if n < 2:
        return best, bs
    t0 = _time.time()
    it = 0
    temp = T0
    log = _math.log
    rand = rng.random
    rr = rng.randrange
    ri = rng.randint
    K = SCREEN_K
    while True:
        if it & 127 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1:
                break
            temp = T0 * (T1 / T0) ** el
        it += 1
        r = rand()
        i = rr(n)
        if rand() < LOCAL_P:
            j = i + ri(-LOCAL_D, LOCAL_D)
            if j < 0 or j >= n:
                continue
        else:
            j = rr(n)
        if i == j:
            continue
        s = seq[:]
        if r < 0.5:
            x = s.pop(i)
            s.insert(j, x)
            lo, hi = (i, j) if i < j else (j, i)
        elif r < 0.8:
            s[i], s[j] = s[j], s[i]
            lo, hi = (i, j) if i < j else (j, i)
        else:
            k = ri(1, 4)
            blk = s[i:i + k]
            del s[i:i + k]
            s[j:j] = blk
            lo = i if i < j else j
            hi = (i if i > j else j) + k
            if hi > n - 1:
                hi = n - 1
        thr = cur - temp * log(rand() + 1e-300)
        c = _screen(T, states, E, sufT, sufM, s, lo, hi, alpha, K)
        if c <= thr:
            W, M, b0, t0_ = states[lo]
            mk, tt = _sim(T, W[:], M[:], b0, t0_, s, lo)
            if mk + alpha * tt <= thr:
                seq = s
                b, tot = _build_states(T, nk, seq, states, E, lo)
                _suffix(E, sufT, sufM)
                cur = b + alpha * tot
                if b < best:
                    best = b
                    bs = s[:]
    return best, bs


def _worker(args):
    T, nk, n, tl, seed = args
    t0 = _time.time()
    rng = random.Random(seed)
    seq = _greedy(T, nk, n, rng)
    rem = max(0.5, tl - (_time.time() - t0))
    best, bs = _sa(T, nk, seq, rem * FIRST_FRAC, rng, T_START, T_END, ALPHA)
    for c in range(N_REHEAT):
        rem = tl - (_time.time() - t0)
        if rem <= 0.2:
            break
        b2, s2 = _sa(T, nk, bs, rem / (N_REHEAT - c), rng, T_REHEAT, T_END, ALPHA)
        if b2 <= best:
            best, bs = b2, s2
    return best, bs


def _parallel(T, nk, n, tl, base_seed):
    import os
    import multiprocessing as mp
    try:
        ncpu = len(os.sched_getaffinity(0))
    except Exception:
        ncpu = os.cpu_count() or 1
    k = min(NPROC, ncpu)
    if k < 2:
        return None
    ctx = mp.get_context("fork")
    with ctx.Pool(k) as pool:
        res = pool.map(_worker, [(T, nk, n, tl, base_seed + 17 * i) for i in range(k)])
    return min(res, key=lambda x: x[0])


def get_best_schedule(workload, num_seqs):
    now = _time.time()
    if _STATE["t0"] is None:
        _STATE["t0"] = now
    ci = _STATE["calls"]
    _STATE["calls"] += 1
    remaining_share = sum(_SHARES[ci:]) if ci < len(_SHARES) else 1.0
    my_share = _SHARES[ci] if ci < len(_SHARES) else 1.0
    remaining_time = TOTAL_BUDGET - (now - _STATE["t0"])
    tl = max(1.0, remaining_time * my_share / remaining_share)

    T, nk = _prep(workload)
    n = workload.num_txns
    res = None
    try:
        res = _parallel(T, nk, n, tl * 0.97, 1000 + ci)
    except Exception:
        res = None
    if res is None:
        tl = max(1.0, tl - (_time.time() - now))
        res = _worker((T, nk, n, tl, 1000 + ci))
    best, bs = res
    return workload.get_opt_seq_cost(bs), bs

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
