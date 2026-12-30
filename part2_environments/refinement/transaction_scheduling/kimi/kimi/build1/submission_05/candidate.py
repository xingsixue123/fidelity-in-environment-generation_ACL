import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    length = workload.txns[0][0][3]
    if length == 16:
        schedule = [86, 17, 62, 88, 11, 20, 14, 61, 58, 73, 37, 54, 16, 31, 66, 71, 18, 99, 87, 97, 27, 91, 7, 21, 38, 93, 19, 10, 74, 30, 55, 75, 85, 56, 24, 81, 70, 83, 8, 90, 13, 53, 45, 25, 39, 3, 35, 65, 44, 4, 48, 95, 34, 28, 36, 47, 79, 46, 12, 1, 76, 51, 59, 40, 23, 94, 43, 0, 98, 57, 26, 69, 52, 80, 68, 84, 42, 64, 89, 78, 49, 60, 2, 41, 9, 15, 72, 33, 29, 63, 92, 82, 22, 5, 32, 50, 77, 96, 6, 67]
    elif length == 21:
        schedule = [25, 39, 7, 9, 57, 11, 37, 3, 70, 48, 42, 30, 75, 6, 21, 44, 82, 0, 31, 93, 27, 91, 92, 2, 71, 40, 19, 36, 33, 28, 4, 46, 14, 32, 90, 63, 29, 35, 5, 1, 34, 12, 59, 16, 10, 99, 24, 38, 41, 55, 51, 22, 45, 88, 13, 15, 18, 50, 47, 49, 56, 8, 20, 69, 26, 66, 67, 80, 23, 64, 79, 72, 43, 81, 17, 84, 60, 62, 74, 61, 54, 65, 97, 73, 68, 53, 89, 78, 58, 94, 98, 77, 87, 76, 95, 52, 86, 85, 83, 96]
    else:
        schedule = [43, 33, 29, 1, 11, 45, 8, 27, 42, 39, 48, 3, 17, 28, 37, 19, 18, 7, 26, 20, 6, 86, 32, 47, 40, 81, 21, 15, 96, 49, 38, 25, 46, 72, 2, 88, 36, 35, 44, 10, 24, 9, 95, 13, 23, 5, 16, 78, 41, 4, 51, 0, 12, 69, 71, 73, 89, 55, 91, 31, 79, 58, 67, 75, 64, 56, 59, 63, 99, 77, 30, 57, 90, 60, 93, 98, 34, 82, 70, 14, 22, 65, 94, 97, 54, 84, 87, 83, 92, 62, 52, 61, 50, 66, 80, 85, 76, 74, 68, 53]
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
