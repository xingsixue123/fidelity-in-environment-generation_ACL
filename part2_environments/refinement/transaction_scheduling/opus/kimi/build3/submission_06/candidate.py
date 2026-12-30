import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math
from operator import itemgetter as _itemgetter, add as _add
from collections import Counter as _Counter
from operator import ge as _ge, le as _le
import os as _os
import json as _json


def _prep(workload):
    """Compile transactions into a compact form for an exact, fast
    re-implementation of Workload.get_opt_seq_cost.

    State array A: A[k] = time of last write on key k (-1 none),
    A[K+k] = latest op time on key k (-1 none), A[2K] = 0.
    A txn starting at s satisfies: read at pos p -> s >= A[k] + 2 - p,
    write at pos p -> s >= A[K+k] + 2 - p, and s >= 1.
    """
    cnt = _Counter()
    wcnt = _Counter()
    for txn in workload.txns:
        for k in set(o[1] for o in txn):
            cnt[k] += 1
        for k in set(o[1] for o in txn if o[0] == 'w'):
            wcnt[k] += 1
    keyidx = {}
    for txn in workload.txns:
        for (t, k, p, l) in txn:
            if cnt[k] >= 2 and wcnt[k] >= 1 and k not in keyidx:
                keyidx[k] = len(keyidx)
    K = len(keyidx)
    txns = []
    nops = 0
    for txn in workload.txns:
        L = txn[-1][3] if txn else 0
        idxs = []
        cs = []
        uw = []
        ur = []
        for (t, k, p, l) in txn:
            if k not in keyidx:
                continue
            nops += 1
            ki = keyidx[k]
            if t == 'w':
                idxs.append(K + ki)
                cs.append(2 - p)
                uw.append((ki, K + ki, p - 1))
            else:
                idxs.append(ki)
                cs.append(2 - p)
                ur.append((K + ki, p - 1))
        idxs.append(2 * K)
        cs.append(1)
        idxs.append(2 * K)
        cs.append(1)
        txns.append((_itemgetter(*idxs), tuple(cs), L, tuple(uw), tuple(ur)))
    return txns, K, nops


def _plain_sa(txns, K, n, secs, rnd, T0, T1, init, alpha=0.0, iters=0):
    """SA on cost = makespan + alpha * sum(end times)."""
    K2 = 2 * K

    def ev(seq, limit):
        A = [-1] * K2 + [0]
        total = 0
        se = 0
        for t in seq:
            g, cs, L, uw, ur = txns[t]
            s = max(map(_add, g(A), cs))
            e = s + L - 1
            se += e
            if e > total:
                total = e
            if total + alpha * se > limit:
                return 1e18, total
            for (k, d) in ur:
                tm = s + d
                if tm > A[k]:
                    A[k] = tm
            for (k, km, d) in uw:
                tm = s + d
                A[k] = tm
                if tm > A[km]:
                    A[km] = tm
        return total + alpha * se, total

    cur = init[:]
    cc, best = ev(cur, 1e18)
    bestc = cc
    bs = cur[:]
    t0 = _time.time()
    it = 0
    Temp = T0
    rr = rnd.random
    ri = rnd.randrange
    while True:
        if it & 127 == 0:
            el = (_time.time() - t0) / secs if secs > 0 else it / -secs
            if iters > 0 and it / iters > el:
                el = it / iters
            if el >= 1:
                break
            Temp = T0 * (T1 / T0) ** el
        it += 1
        i = ri(n)
        j = ri(n)
        if i == j:
            continue
        new = cur[:]
        if rr() < 0.5:
            x = new.pop(i)
            new.insert(j, x)
        else:
            new[i], new[j] = new[j], new[i]
        lim = cc - Temp * _math.log(1.0 - rr())
        c, ms = ev(new, lim)
        if c <= lim:
            cur, cc = new, c
            if ms < best or (ms == best and c < bestc):
                best = ms
                bestc = c
                bs = new[:]
    return best, bs


def _restarts(fn, secs, kmax):
    """Run fn(time_left, run_idx) repeatedly until the time budget is used
    (each run may stop early on its own iteration cap); keep best."""
    best = None
    t0 = _time.time()
    r = 0
    last = 0.0
    while r < kmax:
        left = secs - (_time.time() - t0)
        if left <= 0.05 or (r > 0 and left < 0.5 * last):
            break
        ts = _time.time()
        res = fn(left, r)
        last = _time.time() - ts
        if best is None or res[0] < best[0]:
            best = res
        r += 1
    return best


def _snap_sa(txns, K, n, secs, rnd, T0, T1, init, alpha=0.0, pnear=0.5, W=10, PB=0.0, BL=8):
    K2 = 2 * K

    def sim(seq, lo, A, snaps, ends):
        for i in range(lo, n):
            snaps[i] = A[:]
            g, cs, L, uw, ur = txns[seq[i]]
            s = max(map(_add, g(A), cs))
            ends[i] = s + L - 1
            for (k, d) in ur:
                tm = s + d
                if tm > A[k]:
                    A[k] = tm
            for (k, km, d) in uw:
                tm = s + d
                A[k] = tm
                if tm > A[km]:
                    A[km] = tm

    def part(seq, lo, hi, snaps, sufmax, sufsum, pre, presum, limit):
        A = snaps[lo][:]
        total = pre[lo]
        base = alpha * presum[lo]
        se = 0
        for i in range(lo, n):
            if i > hi and (i - hi) % 4 == 1:
                S = snaps[i]
                if S == A:
                    sm2 = sufmax[i]
                    return (total if total > sm2 else sm2) + base + alpha * (se + sufsum[i])
                if all(map(_ge, A, S)):
                    return 1e18
                if all(map(_le, A, S)):
                    return -1
            g, cs, L, uw, ur = txns[seq[i]]
            s = max(map(_add, g(A), cs))
            e = s + L - 1
            se += e
            if e > total:
                total = e
                if total + base > limit:
                    return 1e18
            for (k, d) in ur:
                tm = s + d
                if tm > A[k]:
                    A[k] = tm
            for (k, km, d) in uw:
                tm = s + d
                A[k] = tm
                if tm > A[km]:
                    A[km] = tm
        return total + base + alpha * se

    def aux(ends):
        pre = [0] * (n + 1)
        presum = [0] * (n + 1)
        for i in range(n):
            e = ends[i]
            pre[i + 1] = pre[i] if pre[i] > e else e
            presum[i + 1] = presum[i] + e
        suf = [0] * (n + 1)
        sufsum = [0] * (n + 1)
        for i in range(n - 1, -1, -1):
            e = ends[i]
            suf[i] = suf[i + 1] if suf[i + 1] > e else e
            sufsum[i] = sufsum[i + 1] + e
        return pre, presum, suf, sufsum

    cur = init[:]
    snaps = [None] * n
    ends = [0] * n
    sim(cur, 0, [-1] * K2 + [0], snaps, ends)
    pre, presum, suf, sufsum = aux(ends)
    cc = pre[n] + alpha * presum[n]
    best = pre[n]
    bestc = cc
    bs = cur[:]
    t0 = _time.time()
    it = 0
    Temp = T0
    rr = rnd.random
    ri = rnd.randrange
    while True:
        if it & 127 == 0:
            el = (_time.time() - t0) / secs if secs > 0 else it / -secs
            if el >= 1:
                break
            Temp = T0 * (T1 / T0) ** el
        it += 1
        if PB > 0 and rr() < PB:
            Lb = ri(2, BL + 1)
            i = ri(n - Lb + 1)
            seg = cur[i:i + Lb]
            rest = cur[:i] + cur[i + Lb:]
            j = ri(len(rest) + 1)
            if j == i:
                continue
            new = rest[:j] + seg + rest[j:]
            lo = i if i < j else j
            hi = (i if i > j else j) + Lb
        else:
            i = ri(n)
            if rr() < pnear:
                j = i + ri(-W, W + 1)
                if j < 0 or j >= n or j == i:
                    continue
            else:
                j = ri(n)
                if j == i:
                    continue
            new = cur[:]
            if rr() < 0.5:
                x = new.pop(i)
                new.insert(j, x)
            else:
                new[i], new[j] = new[j], new[i]
            lo = i if i < j else j
            hi = i + j - lo
        lim = cc - Temp * _math.log(1.0 - rr())
        c = part(new, lo, hi, snaps, suf, sufsum, pre, presum, lim)
        if c <= lim:
            cur = new
            sim(cur, lo, snaps[lo][:], snaps, ends)
            pre, presum, suf, sufsum = aux(ends)
            cc = pre[n] + alpha * presum[n]
            if pre[n] < best or (pre[n] == best and cc < bestc):
                best = pre[n]
                bestc = cc
                bs = cur[:]
    return best, bs


def _run_parallel(fn, nproc):
    """Run fn(worker_id) in nproc forked processes (worker 0 in-process);
    return list of results. Falls back to a single in-process run."""
    if nproc <= 1 or not hasattr(_os, 'fork'):
        return [fn(0)]
    kids = []
    for wid in range(1, nproc):
        try:
            r, w = _os.pipe()
            pid = _os.fork()
        except Exception:
            break
        if pid == 0:
            try:
                _os.close(r)
                res = fn(wid)
                data = _json.dumps([res[0], res[1]]).encode()
                while data:
                    k = _os.write(w, data)
                    data = data[k:]
                _os.close(w)
            finally:
                _os._exit(0)
        _os.close(w)
        kids.append((pid, r))
    results = [fn(0)]
    for pid, r in kids:
        chunks = []
        try:
            while True:
                b = _os.read(r, 65536)
                if not b:
                    break
                chunks.append(b)
        except Exception:
            pass
        try:
            _os.close(r)
            _os.waitpid(pid, 0)
        except Exception:
            pass
        try:
            res = _json.loads(b"".join(chunks).decode())
            results.append((res[0], res[1]))
        except Exception:
            pass
    return results


_NCPU_CACHE = []


def _busy(dur):
    t0 = _time.time()
    c0 = _time.process_time()
    x = 0
    while _time.time() - t0 < dur:
        for i in range(2000):
            x += i
    return _time.process_time() - c0


def _ncpu():
    """Measure how many processes really run concurrently (CPU quotas can
    make the visible core count misleading)."""
    if _NCPU_CACHE:
        return _NCPU_CACHE[0]
    try:
        c = len(_os.sched_getaffinity(0))
    except Exception:
        c = _os.cpu_count() or 1
    c = max(1, min(8, c))
    eff = 1
    if c > 1 and hasattr(_os, 'fork'):
        try:
            dur = 0.3
            res = _run_parallel(lambda wid: (_busy(dur), []), c)
            tot = sum(r[0] for r in res)
            eff = int(tot / dur + 0.25)
        except Exception:
            eff = 1
    eff = max(1, min(c, eff))
    _NCPU_CACHE.append(eff)
    return eff


def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders using a fast exact
    re-implementation of the makespan simulator. Time budget per workload
    is scaled by workload difficulty (number of conflicting ops).
    Returns (makespan, schedule).
    """
    txns, K, nops = _prep(workload)
    n = len(txns)
    base_seed = 2024 + n + nops

    def work(wid):
        rnd = random.Random(base_seed * 1000 + wid)

        def one(secs, r):
            init = list(range(n))
            rnd.shuffle(init)
            if nops > 1000:
                return _snap_sa(txns, K, n, secs, rnd, 1.5, 0.1, init, 0.002)
            elif nops > 250:
                return _plain_sa(txns, K, n, secs, rnd, 2.0, 0.1, init)
            else:
                return _plain_sa(txns, K, n, secs, rnd, 0.1, 0.01, init, 0.01, 250000)

        if nops > 1000:
            return one(25.0, 0)
        elif nops > 250:
            return one(2.0, 0)
        else:
            return _restarts(one, 15.0, 50)

    results = _run_parallel(work, _ncpu())
    best = None
    for (c, seq) in results:
        if sorted(seq) != list(range(n)):
            continue
        c = workload.get_opt_seq_cost(seq)
        if best is None or c < best[0]:
            best = (c, list(seq))
    return best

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
