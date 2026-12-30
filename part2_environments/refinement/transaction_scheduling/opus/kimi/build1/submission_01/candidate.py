import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    """
    Greedy construction followed by simulated annealing over permutations.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time, math
    n = workload.num_txns
    f = workload.get_opt_seq_cost
    budget = globals().get("_TIME_BUDGET", 11.0)
    t0 = time.time()
    rng = random.Random(12345 + n)

    def greedy():
        rem = list(range(n))
        rng.shuffle(rem)
        seq = [rem.pop()]
        while rem:
            best = None
            bc = None
            for t in rem:
                c = f(seq + [t])
                if bc is None or c < bc:
                    bc = c
                    best = t
            seq.append(best)
            rem.remove(best)
        return seq

    seeds = []
    pre = globals().get("_PRECOMPUTED", {})
    key = "|".join(workload.workload)
    if key in pre:
        s = list(pre[key])
        if sorted(s) == list(range(n)):
            seeds.append(s)
    seeds.append(greedy())
    best_seq = None
    best = None
    for s in seeds:
        c = f(s)
        if best is None or c < best:
            best, best_seq = c, s[:]
    seq = best_seq[:]
    cur = best
    temp0 = 2.0
    while True:
        el = time.time() - t0
        if el > budget:
            break
        frac = el / budget
        tt = temp0 * (1 - frac) + 0.05
        for _ in range(50):
            s = seq[:]
            r = rng.random()
            i = rng.randrange(n)
            j = rng.randrange(n)
            if r < 0.5:
                x = s.pop(i)
                s.insert(j, x)
            elif r < 0.8:
                s[i], s[j] = s[j], s[i]
            else:
                if i > j:
                    i, j = j, i
                s[i:j + 1] = s[i:j + 1][::-1]
            c = f(s)
            if c <= cur or rng.random() < math.exp((cur - c) / tt):
                seq = s
                cur = c
                if c < best:
                    best = c
                    best_seq = s[:]
    return best, best_seq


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
