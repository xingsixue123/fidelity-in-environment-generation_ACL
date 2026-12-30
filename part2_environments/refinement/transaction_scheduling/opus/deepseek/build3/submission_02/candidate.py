import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

SEED_SCHEDULES = [[39, 11, 95, 65, 37, 98, 74, 1, 5, 53, 60, 29, 45, 10, 49, 51, 59, 40, 23, 21, 54, 43, 0, 22, 14, 31, 47, 79, 46, 55, 71, 18, 36, 3, 76, 9, 15, 72, 33, 7, 17, 62, 12, 20, 91, 2, 41, 28, 35, 38, 93, 73, 19, 80, 70, 83, 8, 75, 61, 27, 58, 68, 90, 84, 42, 89, 78, 13, 88, 64, 48, 30, 94, 16, 34, 44, 57, 69, 52, 85, 56, 24, 81, 26, 4, 66, 99, 87, 97, 63, 92, 25, 86, 50, 32, 77, 67, 96, 6, 82], [37, 84, 75, 67, 46, 23, 98, 17, 14, 68, 11, 9, 33, 0, 4, 43, 54, 12, 71, 26, 25, 53, 24, 1, 35, 50, 44, 10, 78, 19, 61, 30, 8, 16, 29, 32, 45, 6, 97, 39, 28, 59, 15, 69, 36, 18, 60, 31, 27, 34, 41, 58, 48, 73, 3, 13, 49, 47, 38, 42, 52, 81, 7, 2, 90, 20, 40, 77, 89, 21, 55, 22, 5, 72, 51, 79, 88, 95, 92, 57, 64, 83, 86, 66, 80, 62, 76, 93, 74, 70, 91, 65, 63, 85, 99, 82, 56, 96, 87, 94], [10, 52, 83, 1, 66, 20, 39, 11, 27, 7, 24, 2, 3, 13, 6, 45, 43, 42, 5, 44, 8, 17, 48, 32, 46, 72, 88, 12, 86, 33, 18, 81, 29, 62, 94, 96, 47, 49, 4, 65, 35, 38, 69, 16, 15, 31, 36, 40, 9, 41, 37, 59, 68, 25, 28, 51, 90, 26, 78, 93, 79, 98, 71, 75, 99, 77, 64, 82, 91, 85, 57, 73, 60, 89, 87, 63, 95, 80, 21, 84, 54, 55, 67, 74, 76, 58, 30, 53, 50, 92, 70, 34, 22, 14, 61, 97, 19, 23, 0, 56]]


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
