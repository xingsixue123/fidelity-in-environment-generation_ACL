import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import time as _time
import math as _math

TOTAL_BUDGET = 500.0          # seconds of search across all three workloads
_SHARES = [0.6, 0.07, 0.33]   # share of budget per call (calls happen in order W1, W2, W3)
_STATE = {"calls": 0, "t0": None}
ALPHA = 0.02
T_START = 3.0
T_END = 0.05
NPROC = 8
FIRST_FRAC = 0.4
N_REHEAT = 4
T_REHEAT = 0.5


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


def _run_from(T, W, M, best, tot, seq, lo, alpha, bound):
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
            if best > bound:
                return 1e18, best
    return best + alpha * tot, best


def _build_states(T, nk, seq, states, lo):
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
        tot += e
        if e > b:
            b = e
    return b, tot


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
    b, tot = _build_states(T, nk, seq, states, 0)
    cur = b + alpha * tot
    best = b
    bs = seq[:]
    t0 = _time.time()
    it = 0
    temp = T0
    log = _math.log
    rand = rng.random
    rr = rng.randrange
    while True:
        if it & 127 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1:
                break
            temp = T0 * (T1 / T0) ** el
        it += 1
        i = rr(n)
        j = rr(n)
        if i == j:
            continue
        s = seq[:]
        r = rand()
        if r < 0.5:
            x = s.pop(i)
            s.insert(j, x)
        elif r < 0.8:
            s[i], s[j] = s[j], s[i]
        else:
            k = rng.randint(1, 4)
            blk = s[i:i + k]
            del s[i:i + k]
            s[j:j] = blk
        lo = i if i < j else j
        thr = cur - temp * log(rand() + 1e-300)
        W, M, b0, tt = states[lo]
        c, mk = _run_from(T, W[:], M[:], b0, tt, s, lo, alpha, thr)
        if c <= thr:
            seq = s
            cur = c
            _build_states(T, nk, seq, states, lo)
            if mk < best:
                best = mk
                bs = s[:]
    return best, bs


def _worker(args):
    T, nk, n, tl, seed, init, t_start = args
    t0 = _time.time()
    rng = random.Random(seed)
    seq = init if init is not None else _greedy(T, nk, n, rng)
    rem = max(0.2, tl - (_time.time() - t0))
    return _sa(T, nk, seq, rem, rng, t_start, T_END, ALPHA)


def _rounds(T, nk, n, tl, base_seed, mapper, k):
    t0 = _time.time()
    first = tl * FIRST_FRAC
    res = mapper([(T, nk, n, first, base_seed + 17 * i, None, T_START) for i in range(k)])
    own = list(res)
    gbest = min(res, key=lambda x: x[0])
    for r in range(N_REHEAT):
        rem = tl - (_time.time() - t0)
        if rem <= 0.3:
            break
        seg = rem / (N_REHEAT - r)
        jobs = []
        for i in range(k):
            init = gbest[1] if (i % 2 == 0 or k == 1) else own[i][1]
            jobs.append((T, nk, n, seg, base_seed + 1000 * (r + 1) + 17 * i, init[:], T_REHEAT))
        res = mapper(jobs)
        for i in range(k):
            if res[i][0] <= own[i][0]:
                own[i] = res[i]
        cand = min(res, key=lambda x: x[0])
        if cand[0] <= gbest[0]:
            gbest = cand
    return gbest


def _parallel(T, nk, n, tl, base_seed):
    import os
    import multiprocessing as mp
    ncpu = os.cpu_count() or 1
    k = min(NPROC, ncpu)
    if k < 2:
        return None
    ctx = mp.get_context("fork")
    with ctx.Pool(k) as pool:
        return _rounds(T, nk, n, tl, base_seed, pool.map, k)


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
        res = _rounds(T, nk, n, tl, 1000 + ci, lambda jobs: [_worker(j) for j in jobs], 1)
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
