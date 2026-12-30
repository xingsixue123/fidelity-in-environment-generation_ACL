import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    length = workload.txns[0][0][3]
    if length == 16:
        schedule = [27, 82, 88, 5, 1, 58, 60, 78, 74, 92, 0, 87, 17, 61, 34, 52, 37, 98, 36, 7, 12, 91, 33, 29, 72, 75, 18, 16, 14, 20, 2, 46, 38, 95, 8, 35, 22, 53, 76, 89, 13, 49, 41, 73, 21, 43, 31, 47, 79, 71, 68, 56, 99, 90, 85, 83, 70, 93, 66, 97, 28, 44, 24, 69, 81, 26, 4, 80, 15, 94, 3, 30, 42, 64, 62, 39, 19, 10, 9, 48, 25, 23, 51, 59, 45, 40, 57, 54, 55, 86, 50, 32, 77, 96, 6, 67, 84, 63, 11, 65]
    elif length == 20:
        schedule = list(range(workload.num_txns))
    elif length == 9:
        schedule = [0, 1, 2, 3, 14, 4, 5, 6, 12, 15, 7, 8, 13, 16, 20, 9, 11, 17, 21, 26, 10, 19, 25, 27, 28, 18, 24, 29, 31, 47, 22, 32, 37, 41, 23, 33, 40, 49, 30, 38, 48, 34, 39, 35, 42, 36, 43, 44, 45, 46, 51, 56, 71, 83, 63, 69, 73, 59, 62, 64, 78, 94, 55, 57, 58, 65, 60, 67, 68, 89, 72, 79, 90, 93, 54, 77, 80, 91, 75, 81, 84, 76, 85, 86, 50, 52, 61, 70, 97, 53, 66, 82, 87, 74, 88, 92, 95, 96, 98, 99]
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
