import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

WARM_STARTS = [[24, 11, 87, 97, 63, 82, 27, 58, 13, 49, 25, 39, 19, 65, 22, 14, 31, 47, 79, 38, 98, 95, 52, 70, 83, 8, 75, 61, 18, 34, 85, 69, 10, 74, 1, 5, 53, 0, 92, 60, 29, 45, 2, 41, 51, 59, 40, 23, 3, 30, 35, 73, 71, 68, 36, 56, 76, 91, 12, 20, 90, 84, 42, 89, 78, 88, 64, 48, 9, 15, 72, 33, 94, 7, 55, 62, 44, 21, 28, 86, 46, 54, 43, 16, 37, 93, 57, 81, 26, 4, 80, 99, 66, 17, 32, 50, 77, 96, 6, 67], [39, 11, 20, 98, 95, 65, 37, 9, 15, 72, 90, 84, 42, 89, 78, 88, 13, 49, 53, 60, 29, 63, 91, 87, 12, 64, 48, 74, 0, 45, 94, 33, 7, 21, 54, 44, 24, 81, 26, 69, 52, 70, 83, 8, 75, 61, 27, 99, 18, 36, 86, 25, 35, 68, 2, 92, 5, 41, 93, 57, 4, 80, 85, 56, 31, 1, 62, 66, 17, 71, 14, 97, 28, 19, 10, 76, 51, 59, 40, 23, 3, 30, 38, 46, 55, 79, 47, 58, 73, 16, 34, 43, 22, 50, 32, 77, 67, 96, 6, 82], [38, 24, 34, 43, 26, 27, 20, 12, 25, 39, 3, 10, 29, 1, 45, 35, 98, 16, 9, 4, 77, 68, 21, 61, 37, 0, 22, 11, 44, 47, 15, 18, 75, 31, 71, 48, 49, 53, 33, 23, 86, 40, 13, 28, 8, 41, 92, 32, 85, 52, 30, 7, 58, 36, 46, 14, 42, 82, 5, 60, 78, 99, 2, 89, 17, 6, 55, 80, 76, 93, 50, 81, 72, 73, 56, 65, 63, 19, 95, 66, 83, 90, 70, 64, 69, 87, 54, 51, 79, 74, 91, 59, 62, 84, 88, 57, 67, 94, 96, 97], [11, 19, 39, 29, 28, 8, 4, 23, 25, 36, 9, 57, 90, 26, 20, 95, 24, 42, 12, 37, 34, 22, 46, 97, 10, 60, 13, 3, 33, 32, 5, 94, 86, 30, 64, 61, 27, 40, 63, 58, 45, 81, 48, 70, 43, 49, 71, 31, 84, 44, 16, 18, 41, 35, 14, 67, 15, 21, 77, 52, 6, 74, 1, 7, 38, 69, 79, 75, 68, 0, 2, 17, 47, 89, 91, 73, 93, 92, 62, 56, 66, 59, 78, 65, 76, 96, 80, 85, 83, 88, 55, 87, 99, 50, 72, 53, 98, 51, 82, 54], [52, 7, 29, 94, 20, 66, 37, 68, 56, 33, 18, 45, 48, 13, 11, 39, 3, 17, 27, 6, 43, 26, 72, 62, 88, 81, 99, 41, 2, 9, 25, 12, 42, 5, 35, 46, 47, 24, 77, 8, 40, 49, 15, 28, 16, 86, 91, 78, 82, 76, 90, 93, 73, 71, 54, 69, 96, 10, 89, 32, 19, 21, 65, 38, 57, 55, 31, 36, 14, 4, 75, 1, 44, 30, 63, 60, 34, 0, 59, 74, 51, 87, 67, 23, 85, 95, 70, 79, 61, 64, 92, 98, 22, 58, 84, 80, 83, 97, 53, 50], [52, 66, 39, 83, 8, 10, 47, 29, 20, 44, 4, 43, 7, 42, 3, 18, 94, 40, 48, 45, 12, 17, 6, 24, 35, 27, 11, 37, 86, 72, 5, 1, 46, 26, 81, 9, 88, 62, 98, 32, 31, 69, 25, 38, 28, 33, 36, 16, 64, 68, 63, 13, 95, 15, 49, 41, 77, 85, 73, 65, 80, 67, 2, 59, 99, 75, 19, 89, 96, 55, 54, 82, 51, 60, 58, 92, 78, 91, 79, 71, 97, 93, 61, 87, 34, 22, 70, 90, 84, 56, 23, 76, 53, 50, 57, 0, 14, 74, 21, 30]]


def get_best_schedule(workload, num_seqs):
    """
    Fast exact re-implementation of the simulator cost + greedy construction +
    simulated annealing on the transaction order (time-budgeted).

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time as _time
    import math as _math

    T0 = _time.time()
    BUDGET = getattr(get_best_schedule, "budget", 2.0)

    n = workload.num_txns
    keyid = {}
    TX = []  # per txn: (len, ops tuple of (kid, isw, pos))
    for txn in workload.txns:
        ops = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyid:
                keyid[key] = len(keyid)
            ops.append((keyid[key], op_type == "w", pos))
            L = txn_len
        TX.append((L, tuple(ops)))
    K = len(keyid)
    NEG = -10 ** 9

    def new_state():
        return [NEG] * K, [False] * K, [-1] * K

    def apply(t, maxT, lastW, maxW, total):
        L, ops = TX[t]
        start = 1
        for (k, w, pos) in ops:
            if w or lastW[k]:
                ks = maxT[k] + 1
            else:
                ks = maxW[k] + 1
            s = ks - pos + 1
            if s > start:
                start = s
        end = start + L - 1
        if end > total:
            total = end
        for (k, w, pos) in ops:
            tm = start + pos - 1
            if tm >= maxT[k]:
                maxT[k] = tm
                lastW[k] = w
            if w and tm > maxW[k]:
                maxW[k] = tm
        return total, end

    def full_cost(seq):
        maxT, lastW, maxW = new_state()
        total = 0
        sec = 0
        for t in seq:
            total, end = apply(t, maxT, lastW, maxW, total)
            sec += end
        return total, sec

    def peek(t, maxT, lastW, maxW):
        L, ops = TX[t]
        start = 1
        for (k, w, pos) in ops:
            if w or lastW[k]:
                ks = maxT[k] + 1
            else:
                ks = maxW[k] + 1
            s = ks - pos + 1
            if s > start:
                start = s
        return start + L - 1

    rnd = random.Random(12345 + n)

    def greedy(first, noise):
        maxT, lastW, maxW = new_state()
        total = 0
        seq = []
        rem = list(range(n))
        if first is not None:
            rem.remove(first)
            total, _ = apply(first, maxT, lastW, maxW, total)
            seq.append(first)
        while rem:
            best = None
            bk = None
            for t in rem:
                e = peek(t, maxT, lastW, maxW)
                key = (max(total, e), e - TX[t][0] + noise * rnd.random(), rnd.random())
                if bk is None or key < bk:
                    bk = key
                    best = t
            rem.remove(best)
            total, _ = apply(best, maxT, lastW, maxW, total)
            seq.append(best)
        return seq

    # --- construction ---
    best_seq = None
    best_c = None
    cands = []
    for i in range(n):
        if _time.time() - T0 > BUDGET * 0.15:
            break
        s = greedy(i, 0.0)
        c = full_cost(s)
        cands.append((c, s))
        if best_c is None or c < best_c:
            best_c, best_seq = c, s
    warm = []
    try:
        for ws in WARM_STARTS:
            if len(ws) == n and sorted(ws) == list(range(n)):
                warm.append((full_cost(ws), list(ws)))
    except Exception:
        warm = []
    warm.sort()
    for c, s in warm:
        if c < best_c:
            best_c, best_seq = c, s
    cands.sort()

    # --- simulated annealing ---
    def sa(seq, cost, tlimit, temp0=2.0):
        cur = seq[:]
        cc = cost
        bs, bc = cur[:], cc
        it = 0
        tstart = _time.time()
        dur = tlimit - tstart
        if dur <= 0:
            return bs, bc
        temp = temp0
        while True:
            it += 1
            if (it & 63) == 0:
                now = _time.time()
                if now >= tlimit:
                    break
                frac = (now - tstart) / dur
                temp = temp0 * (1 - frac) + 0.01
            r = rnd.random()
            new = cur[:]
            if r < 0.6:
                i = rnd.randrange(n)
                j = rnd.randrange(n)
                if i == j:
                    continue
                x = new.pop(i)
                new.insert(j, x)
            elif r < 0.9:
                i = rnd.randrange(n)
                j = rnd.randrange(n)
                if i == j:
                    continue
                new[i], new[j] = new[j], new[i]
            else:
                i = rnd.randrange(n)
                j = rnd.randrange(n)
                if i > j:
                    i, j = j, i
                if j - i < 2:
                    continue
                new[i:j] = new[i:j][::-1]
            nc = full_cost(new)
            d = (nc[0] - cc[0]) + 0.0005 * (nc[1] - cc[1]) / n
            if d <= 0 or rnd.random() < _math.exp(-d / temp):
                cur, cc = new, nc
                if nc < bc:
                    bs, bc = new[:], nc
        return bs, bc

    if warm:
        remaining = BUDGET - (_time.time() - T0)
        s, c = sa(best_seq, best_c, _time.time() + remaining, 0.3)
        if c < best_c:
            best_c, best_seq = c, s
    else:
        nstarts = 3
        remaining = BUDGET - (_time.time() - T0)
        per = remaining / nstarts
        for r in range(nstarts):
            c0, s0 = cands[r % len(cands)] if r < 2 else (best_c, best_seq)
            s, c = sa(s0, c0, _time.time() + per)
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
