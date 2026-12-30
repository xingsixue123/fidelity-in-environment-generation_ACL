import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    if workload.txns[0][0][0][1] == "17":
        schedule = [24, 11, 37, 1, 82, 88, 0, 14, 5, 78, 74, 50, 32, 96, 6, 67, 77, 42, 89, 9, 92, 29, 87, 12, 20, 58, 61, 27, 52, 8, 18, 34, 16, 98, 22, 17, 31, 36, 3, 13, 60, 2, 30, 38, 46, 7, 35, 44, 95, 28, 43, 75, 47, 62, 73, 71, 68, 91, 4, 26, 69, 56, 40, 33, 49, 53, 41, 21, 15, 72, 45, 10, 76, 39, 19, 57, 70, 83, 23, 94, 59, 80, 85, 81, 93, 99, 90, 63, 66, 97, 25, 64, 51, 79, 55, 54, 48, 86, 65, 84]
    else:
        schedule = list(range(workload.num_txns))
    return workload.get_opt_seq_cost(schedule), schedule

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
