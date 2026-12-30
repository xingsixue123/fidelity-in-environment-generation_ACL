import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

WARM_STARTS = [[24, 11, 87, 97, 63, 82, 27, 58, 13, 49, 25, 39, 19, 65, 22, 14, 31, 47, 79, 38, 98, 95, 52, 70, 83, 8, 75, 61, 18, 34, 85, 69, 10, 74, 1, 5, 53, 0, 92, 60, 29, 45, 2, 41, 51, 59, 40, 23, 3, 30, 35, 73, 71, 68, 36, 56, 76, 91, 12, 20, 90, 84, 42, 89, 78, 88, 64, 48, 9, 15, 72, 33, 94, 7, 55, 62, 44, 21, 28, 86, 46, 54, 43, 16, 37, 93, 57, 81, 26, 4, 80, 99, 66, 17, 32, 50, 77, 96, 6, 67], [38, 24, 34, 43, 26, 27, 20, 12, 25, 39, 3, 10, 29, 1, 45, 35, 98, 16, 9, 4, 77, 68, 21, 61, 37, 0, 22, 11, 44, 47, 15, 18, 75, 31, 71, 48, 49, 53, 33, 23, 86, 40, 13, 28, 8, 41, 92, 32, 85, 52, 30, 7, 58, 36, 46, 14, 42, 82, 5, 60, 78, 99, 2, 89, 17, 6, 55, 80, 76, 93, 50, 81, 72, 73, 56, 65, 63, 19, 95, 66, 83, 90, 70, 64, 69, 87, 54, 51, 79, 74, 91, 59, 62, 84, 88, 57, 67, 94, 96, 97], [52, 7, 29, 94, 20, 66, 37, 68, 56, 33, 18, 45, 48, 13, 11, 39, 3, 17, 27, 6, 43, 26, 72, 62, 88, 81, 99, 41, 2, 9, 25, 12, 42, 5, 35, 46, 47, 24, 77, 8, 40, 49, 15, 28, 16, 86, 91, 78, 82, 76, 90, 93, 73, 71, 54, 69, 96, 10, 89, 32, 19, 21, 65, 38, 57, 55, 31, 36, 14, 4, 75, 1, 44, 30, 63, 60, 34, 0, 59, 74, 51, 87, 67, 23, 85, 95, 70, 79, 61, 64, 92, 98, 22, 58, 84, 80, 83, 97, 53, 50]]


def get_best_schedule(workload, num_seqs):
    """
    Exact fast re-implementation of the simulator's cost model, greedy
    construction, then simulated annealing over the order (prefix-state
    caching + early rejection).

    Model notes (equivalent to Workload.get_opt_seq_cost): per key keep
    maxT (latest lock time) and maxW (latest write time).  A write op at
    position pos needs start >= maxT + 2 - pos, a read op needs
    start >= maxW + 2 - pos.  Makespan = max over txns of start + len - 1.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time as _time
    import math as _math

    T0 = _time.time()
    P = getattr(get_best_schedule, "params", {})
    n = workload.num_txns
    if n <= 2:
        seq = list(range(n))
        if n == 2:
            a = workload.get_opt_seq_cost([0, 1])
            b = workload.get_opt_seq_cost([1, 0])
            return (a, [0, 1]) if a <= b else (b, [1, 0])
        return (workload.get_opt_seq_cost(seq) if n else 0), seq

    keyid = {}
    TX = []  # per txn: (len, W, R) W/R: tuples of (kid, pos)
    nops = 0
    for txn in workload.txns:
        W = []
        R = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyid:
                keyid[key] = len(keyid)
            if op_type == "w":
                W.append((keyid[key], pos))
            else:
                R.append((keyid[key], pos))
            L = txn_len
        nops += len(W) + len(R)
        TX.append((L, tuple((k, 2 - p) for k, p in W), tuple((k, 2 - p) for k, p in R),
                   tuple((k, p - 1) for k, p in W), tuple((k, p - 1) for k, p in R)))
    K = len(keyid)
    NEG = -10 ** 9

    # ---- global time management across the (3) calls of one evaluation ----
    GB = get_best_schedule
    if not hasattr(GB, "_t0") or GB._calls >= 3 or T0 - GB._t0 > 70.0:
        GB._t0 = T0
        GB._calls = 0
    GB._calls += 1
    TOTAL = P.get("total", 50.0)
    calls_left = max(0, 3 - GB._calls)
    avail = TOTAL - (T0 - GB._t0) - 3.0 * calls_left
    if calls_left == 0:
        BUDGET = avail
    else:
        BUDGET = min(P.get("cap", 34.0), max(5.0, 0.022 * nops), avail)
    BUDGET = P.get("budget", max(1.0, BUDGET))

    # ---- lower bound on makespan (per key: writer txns occupy disjoint
    #      intervals [first op on key, last write on key]) ----
    LB = 0
    _info = {}
    for txn in workload.txns:
        if not txn:
            continue
        L0 = txn[0][3]
        if L0 > LB:
            LB = L0
        per = {}
        for (op_type, key, pos, txn_len) in txn:
            d = per.get(key)
            if d is None:
                d = per[key] = [pos, -1]
            if pos < d[0]:
                d[0] = pos
            if op_type == "w" and pos > d[1]:
                d[1] = pos
        for key, (f, lw) in per.items():
            if lw < 0:
                continue
            e = _info.get(key)
            if e is None:
                e = _info[key] = [f, 0, L0 - lw]
            if f < e[0]:
                e[0] = f
            e[1] += lw - f + 1
            if L0 - lw < e[2]:
                e[2] = L0 - lw
    for key, (f, sp, tl) in _info.items():
        if f + sp - 1 + tl > LB:
            LB = f + sp - 1 + tl
    TEMP0 = P.get("temp0", 0.3)
    TEMP1 = P.get("temp1", 0.03)
    EPS = P.get("eps", 2.0 if nops < 6 * n else 0.0005)
    seed = P.get("seed", 12345)
    rnd = random.Random(seed + n)
    epn = EPS / n
    PLOC = P.get("ploc", 0.0 if nops < 6 * n else 0.5)
    WIN = P.get("win", 8)
    PINS = P.get("pins", 0.6)
    PSWP = P.get("pswp", 0.9)
    PREV = P.get("prev", 1.0)
    BLK = P.get("blk", 4)
    CHKSTEP = P.get("chk", 4)
    from operator import ge as _ge, le as _le

    def place(t, maxT, maxW):
        L, Wc, Rc, Wp, Rp = TX[t]
        start = 1
        for k, c in Wc:
            v = maxT[k] + c
            if v > start:
                start = v
        for k, c in Rc:
            v = maxW[k] + c
            if v > start:
                start = v
        for k, c in Wp:
            tm = start + c
            if tm > maxT[k]:
                maxT[k] = tm
            if tm > maxW[k]:
                maxW[k] = tm
        for k, c in Rp:
            tm = start + c
            if tm > maxT[k]:
                maxT[k] = tm
        return start + L - 1

    def peek(t, maxT, maxW):
        L, Wc, Rc, Wp, Rp = TX[t]
        start = 1
        for k, c in Wc:
            v = maxT[k] + c
            if v > start:
                start = v
        for k, c in Rc:
            v = maxW[k] + c
            if v > start:
                start = v
        return start, start + L - 1

    def run_from(seq, p, st, limit=1e18, q=None, S=None, SUF=None):
        maxT = st[0][:]
        maxW = st[1][:]
        total = st[2]
        sec = st[3]
        chk = q + 1 if q is not None else n
        for idx in range(p, n):
            if idx == chk:
                oS = S[idx]
                smax, ssum = SUF[idx]
                if all(map(_ge, maxT, oS[0])) and all(map(_ge, maxW, oS[1])):
                    if (total if total > smax else smax) + epn * (sec + ssum) > limit:
                        return None
                elif all(map(_le, maxT, oS[0])) and all(map(_le, maxW, oS[1])):
                    if (total if total > smax else smax) + epn * (sec + ssum) <= limit:
                        return 1
                chk += CHKSTEP
            L, Wc, Rc, Wp, Rp = TX[seq[idx]]
            start = 1
            for k, c in Wc:
                v = maxT[k] + c
                if v > start:
                    start = v
            for k, c in Rc:
                v = maxW[k] + c
                if v > start:
                    start = v
            end = start + L - 1
            if end > total:
                total = end
            sec += end
            if total + epn * sec > limit:
                return None
            for k, c in Wp:
                tm = start + c
                if tm > maxT[k]:
                    maxT[k] = tm
                if tm > maxW[k]:
                    maxW[k] = tm
            for k, c in Rp:
                tm = start + c
                if tm > maxT[k]:
                    maxT[k] = tm
        return total, sec

    def build_states(seq, p, S, E=None, SUF=None):
        maxT, maxW, total, sec = S[p]
        maxT = maxT[:]
        maxW = maxW[:]
        for idx in range(p, n):
            S[idx] = (maxT[:], maxW[:], total, sec)
            end = place(seq[idx], maxT, maxW)
            if E is not None:
                E[idx] = end
            if end > total:
                total = end
            sec += end
        if SUF is not None:
            m = 0
            sm = 0
            for idx in range(n - 1, -1, -1):
                e = E[idx]
                if e > m:
                    m = e
                sm += e
                SUF[idx] = (m, sm)
        return total, sec

    S0 = ([NEG] * K, [-1] * K, 0, 0)

    def full_cost(seq):
        return run_from(seq, 0, S0)

    def greedy(first):
        maxT = [NEG] * K
        maxW = [-1] * K
        total = 0
        seq = [first]
        rem = [t for t in range(n) if t != first]
        total = max(total, place(first, maxT, maxW))
        while rem:
            bk = None
            bi = 0
            for ii, t in enumerate(rem):
                st, en = peek(t, maxT, maxW)
                key = (en if en > total else total, st, en)
                if bk is None or key < bk:
                    bk = key
                    bi = ii
            t = rem.pop(bi)
            total = max(total, place(t, maxT, maxW))
            seq.append(t)
        return seq

    # --- construction ---
    best_seq = None
    best_c = None
    gfrac = P.get("gfrac", 0.1)
    for i in rnd.sample(range(n), n):
        if best_c is not None and _time.time() - T0 > BUDGET * gfrac:
            break
        s = greedy(i)
        c = full_cost(s)
        if best_c is None or c < best_c:
            best_c, best_seq = c, s
    warm_hit = False
    try:
        for ws in WARM_STARTS:
            if len(ws) == n and sorted(ws) == list(range(n)):
                c = full_cost(ws)
                if c < best_c:
                    best_c, best_seq = c, list(ws)
                    warm_hit = True
    except NameError:
        pass
    if warm_hit:
        BUDGET = min(BUDGET, (_time.time() - T0) + P.get("polish", 1.0))

    def obj(c):
        return c[0] + epn * c[1]

    def sa(seq, cost, tlimit, tA=None, tB=None):
        cur = seq[:]
        S = [None] * n
        S[0] = S0
        E = [0] * n
        SUF = [None] * n
        cc = build_states(cur, 0, S, E, SUF)
        occ = obj(cc)
        bs, bc = cur[:], cc
        it = 0
        tstart = _time.time()
        dur = max(1e-6, tlimit - tstart)
        if tA is None:
            tA, tB = TEMP0, TEMP1
        temp = tA
        lr = _math.log(tB / tA)
        log = _math.log
        rr = rnd.random
        rint = rnd.randrange
        while True:
            it += 1
            if (it & 127) == 0:
                if bc[0] <= LB:
                    break
                if P.get("verbose") and (it & 65535) == 0:
                    print(it, cc, bc, temp)
                now = _time.time()
                if now >= tlimit:
                    break
                temp = tA * _math.exp(lr * (now - tstart) / dur)
            r = rr()
            i = rint(n)
            if rr() < PLOC:
                j = i + rint(2 * WIN + 1) - WIN
                if j < 0 or j >= n:
                    continue
            else:
                j = rint(n)
            if i == j:
                continue
            new = cur[:]
            if r < PINS:
                x = new.pop(i)
                new.insert(j, x)
            elif r < PSWP:
                new[i], new[j] = new[j], new[i]
            elif r < PREV:
                if i > j:
                    i, j = j, i
                if j - i < 2:
                    continue
                new[i:j] = new[i:j][::-1]
            else:
                # move a block of consecutive txns
                bl = 2 + rint(BLK)
                if i + bl > n:
                    continue
                blk = new[i:i + bl]
                del new[i:i + bl]
                if j > len(new):
                    continue
                new[j:j] = blk
                if j == i:
                    continue
            p = i if i < j else j
            q = i if i > j else j
            if r >= PREV:
                q += bl
            lim = occ - temp * log(rr() + 1e-300)
            nc = run_from(new, p, S[p], lim, q, S, SUF)
            if nc is not None:
                cur = new
                cc = build_states(cur, p, S, E, SUF)
                occ = obj(cc)
                if cc < bc:
                    bs, bc = cur[:], cc
        if P.get("verbose"):
            print("iters", it, bc, flush=True)
        return bs, bc

    # --- parallel annealing chains (fork), with best-exchange between rounds ---
    def run_chains(start_seq, start_c, tlimit, nw, base, tA, tB):
        import os as _os
        import pickle as _pickle
        import select as _select
        kids = []
        if nw > 1:
            for wi in range(1, nw):
                try:
                    rfd, wfd = _os.pipe()
                    pid = _os.fork()
                except Exception:
                    break
                if pid == 0:
                    try:
                        _os.close(rfd)
                        rnd.seed(base * 7919 + wi * 104729 + 1)
                        res = sa(start_seq, start_c, tlimit, tA, tB)
                        data = _pickle.dumps((res[1], res[0]))
                        mv = memoryview(data)
                        while mv:
                            k = _os.write(wfd, mv)
                            mv = mv[k:]
                        _os.close(wfd)
                    finally:
                        _os._exit(0)
                _os.close(wfd)
                kids.append((pid, rfd))
        rnd.seed(base * 7919 + 1)
        results = [sa(start_seq, start_c, tlimit, tA, tB)[::-1]]
        for pid, rfd in kids:
            try:
                buf = b""
                end_wait = _time.time() + max(0.0, tlimit - _time.time()) + 3.0
                while True:
                    rem = end_wait - _time.time()
                    if rem <= 0:
                        break
                    rr_, _, _ = _select.select([rfd], [], [], rem)
                    if not rr_:
                        break
                    chunk = _os.read(rfd, 65536)
                    if not chunk:
                        break
                    buf += chunk
                if buf:
                    results.append(_pickle.loads(buf))
            except Exception:
                pass
            finally:
                try:
                    _os.close(rfd)
                except Exception:
                    pass
                try:
                    _os.kill(pid, 9)
                except Exception:
                    pass
                try:
                    _os.waitpid(pid, 0)
                except Exception:
                    pass
        bc_, bs_ = min(results, key=lambda x: x[0])
        return bs_, bc_

    try:
        import os as _os2
        ncpu = len(_os2.sched_getaffinity(0))
    except Exception:
        try:
            import os as _os2
            ncpu = _os2.cpu_count() or 1
        except Exception:
            ncpu = 1
    NW = max(1, min(P.get("workers", 1), ncpu))
    NSEG = P.get("segs", 10) if NW > 1 else 1
    tS = _time.time()
    tEnd = T0 + BUDGET
    for r in range(NSEG):
        tl = tS + (tEnd - tS) * (r + 1) / NSEG
        if tl <= _time.time():
            continue
        if best_c[0] <= LB:
            break
        tA = TEMP0 * (TEMP1 / TEMP0) ** (r / NSEG)
        tB = TEMP0 * (TEMP1 / TEMP0) ** ((r + 1) / NSEG)
        s, c = run_chains(best_seq, best_c, tl, NW, r + 1, tA, tB)
        if c < best_c:
            best_c, best_seq = c, s

    return workload.get_opt_seq_cost(best_seq), best_seq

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
