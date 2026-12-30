import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

_SCHED_STATE = {}


def get_best_schedule(workload, num_seqs):
    """
    Beam search construction + parallel simulated annealing over transaction
    orderings, using an exact fast re-implementation of the makespan simulator
    (per key: earliest time for a write / for a read).

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time as _time
    import math
    clock = _time.time
    t_begin = clock()
    n = workload.num_txns
    rng = random.Random(12345 + n)

    # ---------------- preprocessing ----------------
    keyidx = {}
    TW = []
    TR = []
    TL = []
    nops = 0
    for txn in workload.txns:
        ws = []
        rs = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyidx:
                keyidx[key] = len(keyidx)
            (ws if op_type == "w" else rs).append((keyidx[key], pos))
            L = txn_len
            nops += 1
        TW.append(tuple(ws))
        TR.append(tuple(rs))
        TL.append(L)
    K = len(keyidx)

    # ---------------- time budget (shared across the 3 calls) ----------------
    _st = _SCHED_STATE
    if _st.get("calls", 0) % 3 == 0:
        _st["start"] = t_begin
    ci = _st.get("calls", 0) % 3
    _st["calls"] = _st.get("calls", 0) + 1
    TOTAL = 54.0
    used = t_begin - _st["start"]
    if ci == 0:
        TIME_BUDGET = TOTAL * 0.64
    elif ci == 1:
        TIME_BUDGET = min(TOTAL * 0.1, max(0.5, TOTAL - used) * 0.5)
    else:
        TIME_BUDGET = TOTAL - used
    TIME_BUDGET = max(0.5, min(TIME_BUDGET, TOTAL - used))

    # ---------------- simple per-key lower bound ----------------
    LB = max(TL) if TL else 0
    try:
        for kk in range(K):
            spans = 0
            minfirst = None
            mintail = None
            nw_ = 0
            for t in range(n):
                ps = [q for (k_, q) in TW[t] if k_ == kk]
                if not ps:
                    continue
                nw_ += 1
                allp = ps + [q for (k_, q) in TR[t] if k_ == kk]
                f, l = min(allp), max(allp)
                spans += l - f + 1
                minfirst = f if minfirst is None or f < minfirst else minfirst
                tl = TL[t] - l
                mintail = tl if mintail is None or tl < mintail else mintail
            if nw_:
                v = minfirst - 1 + spans + mintail
                if v > LB:
                    LB = v
    except Exception:
        LB = 0

    C = 8

    def make_run(sq, W2):
        def run(seq, a, ck):
            c = a // C
            wl0, rl0, total, sends = ck[c]
            wl = wl0[:]
            rl = rl0[:]
            newck = ck[:c + 1]
            p = c * C
            nxt = p + C
            while p < n:
                if p == nxt:
                    newck.append((wl[:], rl[:], total, sends))
                    nxt += C
                t = seq[p]
                st = 0
                tw = TW[t]
                tr = TR[t]
                for k, q in tw:
                    v = wl[k] - q
                    if v > st:
                        st = v
                for k, q in tr:
                    v = rl[k] - q
                    if v > st:
                        st = v
                st += 1
                end = st + TL[t] - 1
                if end > total:
                    total = end
                if sq:
                    sends += end * end
                else:
                    sends += end
                for k, q in tw:
                    wl[k] = rl[k] = st + q
                for k, q in tr:
                    x = st + q
                    if x > wl[k]:
                        wl[k] = x
                p += 1
            return total * W2 + sends, total, newck
        return run

    init_ck = [([0] * K, [0] * K, 0, 0)]
    # mode: (run, W2, T0, T1, T0 phase 2)
    MODES = [
        (make_run(False, 10000), 10000, 100.0, 2.0, 30.0),
        (make_run(True, 10 ** 8), 10 ** 8, 60000.0, 1000.0, 18000.0),
    ]
    run_lin = MODES[0][0]

    def norm(seq):
        return run_lin(seq, 0, init_ck)[0]

    def beam(B, noise):
        beams = [([], [0] * K, [0] * K, 0, 0, 0)]
        for step in range(n):
            cands = []
            for bi in range(len(beams)):
                seq, wl, rl, total, acc, used_ = beams[bi]
                for t in range(n):
                    if (used_ >> t) & 1:
                        continue
                    st = 0
                    for k, q in TW[t]:
                        v = wl[k] - q
                        if v > st:
                            st = v
                    for k, q in TR[t]:
                        v = rl[k] - q
                        if v > st:
                            st = v
                    st += 1
                    end = st + TL[t] - 1
                    cands.append((total if total > end else end,
                                  acc + end + (rng.random() * noise if noise else 0), bi, t, st))
            cands.sort()
            nb = []
            seen = set()
            for nt, nacc, bi, t, st in cands:
                seq, wl, rl, total, acc, used_ = beams[bi]
                u2 = used_ | (1 << t)
                if u2 in seen:
                    continue
                seen.add(u2)
                wl2 = wl[:]
                rl2 = rl[:]
                for k, q in TW[t]:
                    wl2[k] = rl2[k] = st + q
                for k, q in TR[t]:
                    x = st + q
                    if x > wl2[k]:
                        wl2[k] = x
                nb.append((seq + [t], wl2, rl2, nt, nacc, u2))
                if len(nb) >= B:
                    break
            beams = nb
        return beams[0][0]

    def sa(start, dur, mode, T0, T1):
        run, W2m = MODES[mode][0], MODES[mode][1]
        cur = start[:]
        cur_val, _, cur_ck = run(cur, 0, init_ck)
        bv, bs = cur_val, cur[:]
        st0 = clock()
        deadline = st0 + dur
        span = max(1e-9, dur)
        it = 0
        temp = T0
        LOC = 0.7
        while True:
            if (it & 127) == 0:
                now = clock()
                if now >= deadline or bv // W2m <= LB:
                    break
                frac = (now - st0) / span
                temp = T0 * ((T1 / T0) ** frac)
            it += 1
            i = rng.randrange(n)
            if rng.random() < LOC:
                d = int(rng.expovariate(0.25)) + 1
                j = i + d if rng.random() < 0.5 else i - d
                if j < 0 or j >= n:
                    continue
            else:
                j = rng.randrange(n)
                if i == j:
                    continue
            cand = cur[:]
            r = rng.random()
            a = i if i < j else j
            if r < 0.6:
                x = cand.pop(i)
                cand.insert(j, x)
            elif r < 0.9:
                cand[i], cand[j] = cand[j], cand[i]
            else:
                b_ = i if i > j else j
                cand[a:b_ + 1] = cand[a:b_ + 1][::-1]
            v, _, nck = run(cand, a, cur_ck)
            if v <= cur_val or rng.random() < math.exp((cur_val - v) / temp):
                cur, cur_val, cur_ck = cand, v, nck
                if v < bv:
                    bv, bs = v, cand[:]
        return bs

    NW = 1
    try:
        import os
        NW = len(os.sched_getaffinity(0))
    except Exception:
        try:
            import os
            NW = os.cpu_count() or 1
        except Exception:
            NW = 1
    NW = max(1, min(NW, 8))

    P1 = 0.5
    P2_END = [t_begin + TIME_BUDGET]

    def solve(widx, p2start=None):
        mode = (widx % 2) if 1 else 0
        rng.seed(12345 + n + 7919 * widx + (104729 if p2start is not None else 0))
        if p2start is not None:
            rem = P2_END[0] - clock()
            T0w = MODES[mode][4] * (0.5 + (widx // 2) / max(1, (NW - 1) // 2)) if NW > 2 else MODES[mode][4]
            bs = sa(p2start, max(0.0, rem), mode, T0w, MODES[mode][3])
            return norm(bs), bs
        TB1 = TIME_BUDGET * P1
        best_seq = None
        best_val = None
        for g in range(5):
            s = beam(1, 0.0 if g == 0 else 3.0)
            v = norm(s)
            if best_val is None or v < best_val:
                best_val, best_seq = v, s
        greedy_val = best_val
        tb = clock()
        s = beam(20, 0.0)
        dt = max(1e-3, clock() - tb)
        v = norm(s)
        if v < best_val:
            best_val, best_seq = v, s
        if v < greedy_val and greedy_val // 10000 > LB:
            Bw = int(20 * (TB1 * 0.4) / dt)
            Bw = max(20, min(Bw, 5000))
            s = beam(Bw, 0.0 if widx == 0 else 1.0)
            v = norm(s)
            if v < best_val:
                best_val, best_seq = v, s
        rem = t_begin + TB1 - clock()
        if rem > 0 and best_val // 10000 > LB:
            bs = sa(best_seq, rem, mode, MODES[mode][2], MODES[mode][3])
            v = norm(bs)
            if v < best_val:
                best_val, best_seq = v, bs
        return best_val, best_seq

    def par(task_arg, deadline):
        results = []
        procs = []
        if NW > 1:
            try:
                import multiprocessing as mp
                ctx = mp.get_context("fork")
                for wi in range(1, NW):
                    r_, w_ = ctx.Pipe(False)

                    def child(wi=wi, w_=w_):
                        try:
                            w_.send(solve(wi, task_arg))
                        except Exception:
                            pass
                        w_.close()
                    p_ = ctx.Process(target=child)
                    p_.daemon = True
                    p_.start()
                    w_.close()
                    procs.append((p_, r_))
            except Exception:
                procs = []
        results.append(solve(0, task_arg))
        for p_, r_ in procs:
            try:
                wait = max(0.05, deadline + 1.0 - clock())
                if r_.poll(wait):
                    results.append(r_.recv())
            except Exception:
                pass
            try:
                p_.join(0.05)
                if p_.is_alive():
                    p_.terminate()
            except Exception:
                pass
        good = []
        for v_, s_ in results:
            try:
                if sorted(s_) == list(range(n)):
                    good.append((v_, s_))
            except Exception:
                pass
        good.sort(key=lambda x: x[0])
        if 0:
            print("workers", NW, "results", [v_ // 10000 for v_, _ in good])
        return good

    results = par(None, t_begin + TIME_BUDGET * P1)
    NRND = 3
    p2s = t_begin + TIME_BUDGET * P1
    for rd in range(NRND):
        if not (P1 < 1.0 and results and results[0][0] // 10000 > LB):
            break
        P2_END[0] = p2s + (t_begin + TIME_BUDGET - p2s) * (rd + 1) / NRND
        res2 = par(results[0][1], P2_END[0])
        results = sorted(results + res2, key=lambda x: x[0])

    best_seq = results[0][1] if results else list(range(n))
    ms = workload.get_opt_seq_cost(best_seq)
    return ms, best_seq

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
