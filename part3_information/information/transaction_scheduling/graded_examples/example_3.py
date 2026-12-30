import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    """
    NEH-style insertion construction followed by time-bounded relocate local search.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    import time

    n = workload.num_txns
    budget = 60.0
    t0 = time.time()

    def best_insert(seq, t):
        best_cost, best_seq = None, None
        for pos in range(len(seq) + 1):
            cand = seq[:pos] + [t] + seq[pos:]
            c = workload.get_opt_seq_cost(cand)
            if best_cost is None or c < best_cost:
                best_cost, best_seq = c, cand
        return best_cost, best_seq

    # NEH: longer transactions first, each inserted at its best position
    order = sorted(range(n), key=lambda t: -len(workload.txns[t]))
    seq = []
    for t in order:
        _, seq = best_insert(seq, t)
    cost = workload.get_opt_seq_cost(seq)

    # relocate local search: remove one transaction, reinsert at its best position
    import random
    while time.time() - t0 < budget:
        improved = False
        for t in random.sample(range(n), n):
            if time.time() - t0 >= budget:
                break
            rest = [x for x in seq if x != t]
            c, cand = best_insert(rest, t)
            if c < cost:
                cost, seq, improved = c, cand, True
            elif c == cost:
                seq = cand
        if not improved and time.time() - t0 >= budget:
            break
    return cost, seq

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
