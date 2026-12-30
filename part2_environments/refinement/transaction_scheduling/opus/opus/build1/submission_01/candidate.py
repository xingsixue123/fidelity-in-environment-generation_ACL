import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    import time as _time
    t_begin = _time.time()
    TIME_BUDGET = 14.0
    rng = random.Random(12345 + workload.num_txns)
    n = workload.num_txns
    keyidx = {}
    T = []  # per txn: (length, [(is_w, k, pos)])
    for txn in workload.txns:
        ops = []
        L = 0
        for (op_type, key, pos, txn_len) in txn:
            if key not in keyidx:
                keyidx[key] = len(keyidx)
            ops.append((op_type == "w", keyidx[key], pos))
            L = txn_len
        T.append((L, tuple(ops)))
    K = len(keyidx)

    def evaluate(seq):
        lt = [-1] * K      # last time (-1 = key absent)
        ltw = [False] * K  # last op is write
        lw = [-1] * K      # latest write time
        total = 0
        sends = 0
        for t in seq:
            L, ops = T[t]
            st = 1
            for (w, k, pos) in ops:
                x = lt[k]
                if x >= 0:
                    if w or ltw[k]:
                        ks = x + 1
                    else:
                        y = lw[k]
                        ks = y + 1 if y >= 0 else 0
                    v = ks - pos + 1
                    if v > st:
                        st = v
            end = st + L - 1
            if end > total:
                total = end
            sends += end
            for (w, k, pos) in ops:
                tm = st + pos - 1
                if tm >= lt[k]:
                    lt[k] = tm
                    ltw[k] = w
                if w and tm > lw[k]:
                    lw[k] = tm
        return total, sends

    def greedy(noise):
        lt = [-1] * K
        ltw = [False] * K
        lw = [-1] * K
        rem = list(range(n))
        seq = []
        total = 0
        while rem:
            best = None
            bt = None
            for t in rem:
                L, ops = T[t]
                st = 1
                for (w, k, pos) in ops:
                    x = lt[k]
                    if x >= 0:
                        if w or ltw[k]:
                            ks = x + 1
                        else:
                            y = lw[k]
                            ks = y + 1 if y >= 0 else 0
                        v = ks - pos + 1
                        if v > st:
                            st = v
                end = st + L - 1
                sc = (max(end, total), end + rng.random() * noise)
                if best is None or sc < best:
                    best = sc
                    bt = (t, st)
            t, st = bt
            rem.remove(t)
            seq.append(t)
            L, ops = T[t]
            end = st + L - 1
            if end > total:
                total = end
            for (w, k, pos) in ops:
                tm = st + pos - 1
                if tm >= lt[k]:
                    lt[k] = tm
                    ltw[k] = w
                if w and tm > lw[k]:
                    lw[k] = tm
        return seq

    def score(seq):
        a, b = evaluate(seq)
        return a * 100000 + b, a

    best_seq = None
    best_val = None
    # greedy constructions
    for g in range(12):
        s = greedy(0.0 if g == 0 else 3.0)
        v, _ = score(s)
        if best_val is None or v < best_val:
            best_val, best_seq = v, s
        if _time.time() - t_begin > TIME_BUDGET * 0.2:
            break

    # simulated annealing on insert/swap moves
    cur = best_seq[:]
    cur_val = best_val
    import math
    T0 = 2000.0
    deadline = t_begin + TIME_BUDGET
    it = 0
    temp = T0
    start_sa = _time.time()
    span = deadline - start_sa
    while True:
        if (it & 63) == 0:
            now = _time.time()
            if now >= deadline:
                break
            frac = (now - start_sa) / span
            temp = T0 * (0.001 ** frac)
        it += 1
        cand = cur[:]
        r = rng.random()
        i = rng.randrange(n)
        j = rng.randrange(n)
        if i == j:
            continue
        if r < 0.5:
            x = cand.pop(i)
            cand.insert(j, x)
        elif r < 0.8:
            cand[i], cand[j] = cand[j], cand[i]
        else:
            a, b = (i, j) if i < j else (j, i)
            cand[a:b + 1] = cand[a:b + 1][::-1]
        v, _ = score(cand)
        if v <= cur_val or rng.random() < math.exp((cur_val - v) / temp):
            cur, cur_val = cand, v
            if v < best_val:
                best_val, best_seq = v, cand[:]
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
