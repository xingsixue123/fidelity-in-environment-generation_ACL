import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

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
    BUDGET = getattr(get_best_schedule, "budget", 12.0)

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
    cands.sort()

    # --- simulated annealing ---
    def sa(seq, cost, tlimit):
        cur = seq[:]
        cc = cost
        bs, bc = cur[:], cc
        temp0 = 2.0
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
