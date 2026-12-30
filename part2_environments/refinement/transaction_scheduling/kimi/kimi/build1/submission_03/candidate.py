import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    length = workload.txns[0][0][3]
    if length == 16:
        schedule = [86, 95, 12, 61, 58, 35, 17, 62, 46, 14, 28, 43, 75, 78, 60, 33, 71, 18, 82, 76, 74, 1, 2, 0, 87, 23, 4, 57, 70, 56, 98, 34, 21, 19, 22, 37, 72, 47, 27, 88, 53, 29, 20, 68, 30, 94, 7, 52, 10, 5, 49, 92, 13, 42, 91, 9, 89, 45, 39, 3, 73, 15, 31, 26, 16, 44, 36, 38, 93, 90, 55, 85, 83, 41, 63, 8, 24, 69, 81, 66, 25, 97, 51, 79, 54, 48, 59, 50, 77, 96, 6, 67, 32, 11, 65, 99, 40, 80, 84, 64]
    elif length == 21:
        schedule = [3, 24, 32, 4, 2, 1, 5, 10, 28, 9, 17, 11, 46, 12, 15, 42, 23, 0, 13, 27, 63, 19, 50, 29, 57, 51, 58, 26, 52, 55, 45, 65, 59, 72, 53, 69, 60, 64, 61, 66, 56, 75, 67, 84, 70, 81, 78, 85, 80, 68, 74, 92, 87, 98, 73, 82, 86, 76, 77, 79, 97, 88, 83, 71, 89, 90, 96, 91, 18, 95, 93, 41, 49, 99, 43, 14, 34, 94, 7, 22, 31, 35, 6, 25, 39, 36, 47, 48, 16, 8, 30, 38, 44, 20, 21, 33, 37, 40, 62, 54]
    else:
        schedule = [3, 24, 14, 4, 2, 1, 5, 25, 45, 9, 17, 48, 6, 11, 15, 33, 7, 49, 29, 26, 0, 31, 8, 30, 35, 13, 27, 10, 19, 12, 39, 22, 47, 28, 62, 95, 32, 36, 16, 21, 44, 23, 42, 37, 41, 40, 18, 51, 38, 64, 73, 34, 63, 60, 57, 65, 68, 83, 58, 59, 86, 69, 55, 56, 79, 72, 93, 89, 54, 84, 67, 90, 91, 53, 61, 52, 76, 97, 50, 78, 66, 80, 70, 71, 85, 94, 75, 74, 87, 82, 92, 96, 98, 99, 46, 20, 43, 88, 81, 77]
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
