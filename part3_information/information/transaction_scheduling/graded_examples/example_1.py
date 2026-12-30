import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    """Multi-start greedy: at each step try every remaining transaction, keep the best; best over several random starts."""
    n = workload.num_txns
    best_cost, best_seq = None, None
    for _ in range(num_seqs):
        start = random.randint(0, n - 1)
        seq = [start]
        remaining = [x for x in range(n) if x != start]
        while remaining:
            best_t, best_c = None, None
            for t in remaining:
                c = workload.get_opt_seq_cost(seq + [t])
                if best_c is None or c < best_c:
                    best_c, best_t = c, t
            seq.append(best_t)
            remaining.remove(best_t)
        cost = workload.get_opt_seq_cost(seq)
        if best_cost is None or cost < best_cost:
            best_cost, best_seq = cost, seq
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
