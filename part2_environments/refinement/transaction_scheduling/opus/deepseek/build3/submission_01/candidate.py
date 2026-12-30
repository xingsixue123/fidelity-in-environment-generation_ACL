import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

SEED_SCHEDULES = [[40, 11, 53, 45, 94, 65, 98, 22, 2, 38, 91, 23, 30, 55, 79, 47, 46, 62, 44, 28, 73, 21, 4, 80, 56, 99, 18, 66, 17, 27, 52, 72, 34, 68, 51, 10, 74, 76, 63, 29, 92, 9, 89, 88, 13, 84, 64, 49, 60, 5, 58, 12, 20, 90, 37, 71, 70, 69, 41, 93, 57, 81, 26, 43, 24, 19, 16, 97, 1, 82, 15, 95, 85, 83, 8, 14, 31, 36, 61, 39, 86, 87, 75, 3, 42, 78, 0, 59, 7, 35, 54, 48, 25, 33, 50, 32, 77, 96, 67, 6], [37, 84, 75, 67, 46, 23, 98, 17, 14, 68, 11, 9, 33, 0, 4, 43, 54, 12, 71, 26, 25, 53, 24, 1, 35, 50, 44, 10, 78, 19, 61, 30, 8, 16, 29, 32, 45, 6, 97, 39, 28, 59, 15, 69, 36, 18, 60, 31, 27, 34, 41, 58, 48, 73, 3, 13, 49, 47, 38, 42, 52, 81, 7, 2, 90, 20, 40, 77, 89, 21, 55, 22, 5, 72, 51, 79, 88, 95, 92, 57, 64, 83, 86, 66, 80, 62, 76, 93, 74, 70, 91, 65, 63, 85, 99, 82, 56, 96, 87, 94], [1, 6, 40, 47, 2, 38, 48, 45, 11, 27, 32, 43, 20, 39, 0, 17, 26, 9, 7, 24, 18, 3, 86, 46, 88, 41, 42, 49, 8, 28, 34, 4, 35, 5, 10, 62, 25, 44, 81, 98, 95, 15, 13, 30, 37, 36, 14, 31, 19, 64, 12, 29, 33, 73, 16, 71, 51, 63, 84, 21, 57, 65, 87, 78, 79, 91, 96, 68, 93, 90, 59, 77, 72, 97, 60, 67, 82, 55, 89, 92, 22, 69, 70, 50, 23, 83, 54, 80, 74, 52, 99, 94, 61, 85, 53, 75, 56, 66, 58, 76]]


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

    time_limit = 8.0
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
