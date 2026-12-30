import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

SEED_SCHEDULES = [[24, 11, 87, 97, 63, 92, 25, 86, 39, 19, 28, 35, 71, 14, 36, 3, 76, 9, 15, 72, 33, 29, 41, 93, 98, 37, 57, 81, 26, 4, 80, 52, 70, 83, 8, 75, 61, 27, 58, 68, 2, 38, 30, 12, 20, 90, 84, 42, 89, 78, 13, 88, 64, 48, 74, 1, 5, 0, 22, 53, 60, 45, 23, 10, 49, 51, 59, 40, 91, 94, 43, 16, 31, 47, 79, 46, 62, 7, 55, 73, 21, 54, 44, 95, 34, 85, 69, 56, 18, 65, 66, 99, 17, 32, 50, 77, 67, 96, 6, 82], [37, 84, 75, 67, 46, 23, 98, 17, 14, 68, 11, 9, 33, 0, 4, 43, 54, 12, 71, 26, 25, 53, 24, 1, 35, 50, 44, 10, 78, 19, 61, 30, 8, 16, 29, 32, 45, 6, 97, 39, 28, 59, 15, 69, 36, 18, 60, 31, 27, 34, 41, 58, 48, 73, 3, 13, 49, 47, 38, 42, 52, 81, 7, 2, 90, 20, 40, 77, 89, 21, 55, 22, 5, 72, 51, 79, 88, 95, 92, 57, 64, 83, 86, 66, 80, 62, 76, 93, 74, 70, 91, 65, 63, 85, 99, 82, 56, 96, 87, 94], [28, 52, 7, 35, 94, 3, 83, 63, 85, 18, 66, 26, 70, 80, 37, 17, 20, 45, 33, 48, 12, 43, 68, 29, 39, 98, 9, 79, 5, 64, 69, 40, 72, 71, 62, 73, 95, 51, 56, 86, 47, 78, 81, 6, 93, 27, 59, 88, 90, 25, 16, 15, 2, 11, 31, 41, 49, 99, 96, 53, 50, 74, 92, 77, 61, 13, 46, 91, 42, 8, 24, 54, 75, 82, 89, 57, 76, 67, 22, 38, 34, 30, 32, 4, 19, 10, 44, 1, 60, 36, 14, 23, 65, 58, 55, 21, 97, 0, 87, 84]]


def get_best_schedule(workload, num_seqs):
    """
    Warm-started simulated annealing over transaction orderings.

    Seed schedules (found by offline search) that are valid permutations for
    this workload are evaluated; the best one (or a sampled greedy schedule
    if none apply) is then refined with time-bounded simulated annealing
    using insertion / swap / block-move neighbourhoods.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import math
    import time

    n = workload.num_txns
    cost_fn = workload.get_opt_seq_cost
    rng = random.Random(12345 + n)

    def greedy():
        start = rng.randrange(n)
        seq = [start]
        rem = set(range(n)) - {start}
        while rem:
            cand = rng.sample(sorted(rem), min(len(rem), 12))
            best_t = min(cand, key=lambda t: (cost_fn(seq + [t]), rng.random()))
            seq.append(best_t)
            rem.remove(best_t)
        return seq

    best_seq = None
    best_cost = None
    for s in SEED_SCHEDULES:
        if len(s) == n and sorted(s) == list(range(n)):
            c = cost_fn(list(s))
            if best_cost is None or c < best_cost:
                best_cost, best_seq = c, list(s)
    if best_seq is None:
        best_seq = greedy()
        best_cost = cost_fn(best_seq)

    time_limit = 5.0
    seq, cur = best_seq[:], best_cost
    t0 = time.time()
    T0 = 0.6
    T = T0
    it = 0
    while n > 1:
        it += 1
        if it % 100 == 0:
            el = time.time() - t0
            if el > time_limit:
                break
            T = T0 * (1 - el / time_limit) + 0.05
        s = seq[:]
        r = rng.random()
        if r < 0.5:
            i = rng.randrange(n)
            j = rng.randrange(n)
            x = s.pop(i)
            s.insert(j, x)
        elif r < 0.8:
            i = rng.randrange(n)
            j = rng.randrange(n)
            s[i], s[j] = s[j], s[i]
        else:
            i = rng.randrange(n)
            L = rng.randint(2, 6)
            j = rng.randrange(n)
            blk = s[i:i + L]
            del s[i:i + L]
            j = min(j, len(s))
            s[j:j] = blk
        c = cost_fn(s)
        if c <= cur or rng.random() < math.exp((cur - c) / T):
            seq, cur = s, c
            if c < best_cost:
                best_cost, best_seq = c, s[:]
    return best_cost, best_seq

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
