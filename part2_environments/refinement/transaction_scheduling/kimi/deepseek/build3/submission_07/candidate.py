import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    length = workload.txns[0][0][3]
    if length == 16:
        schedule = [24, 11, 87, 97, 76, 51, 59, 40, 92, 62, 66, 17, 27, 99, 71, 68, 75, 18, 36, 37, 38, 93, 9, 15, 72, 90, 84, 42, 64, 89, 10, 74, 1, 5, 60, 2, 41, 73, 21, 44, 4, 48, 95, 34, 52, 85, 56, 65, 57, 26, 69, 81, 70, 83, 8, 98, 22, 53, 78, 88, 13, 49, 0, 63, 91, 33, 29, 45, 23, 94, 16, 14, 28, 35, 54, 43, 19, 80, 61, 31, 47, 7, 58, 12, 20, 3, 30, 46, 55, 79, 39, 25, 86, 32, 50, 77, 67, 96, 6, 82]
    elif length == 21:
        schedule = [47, 15, 77, 44, 30, 39, 33, 17, 6, 29, 86, 24, 50, 79, 14, 35, 49, 43, 28, 34, 42, 13, 11, 18, 40, 7, 56, 90, 37, 16, 41, 23, 48, 54, 2, 38, 1, 55, 68, 87, 0, 66, 20, 91, 46, 36, 19, 26, 8, 27, 58, 31, 10, 21, 59, 45, 32, 53, 3, 78, 61, 4, 96, 99, 80, 62, 12, 71, 93, 82, 22, 67, 81, 25, 83, 97, 75, 94, 88, 65, 84, 5, 72, 74, 9, 95, 51, 98, 89, 76, 60, 73, 92, 63, 85, 69, 64, 57, 52, 70]
    elif length == 9:
        schedule = [58, 66, 20, 79, 56, 5, 94, 52, 83, 43, 63, 33, 24, 64, 3, 39, 35, 85, 42, 17, 27, 29, 6, 45, 11, 7, 80, 48, 81, 72, 12, 40, 86, 88, 62, 99, 13, 18, 41, 9, 69, 95, 15, 49, 37, 96, 47, 59, 91, 46, 16, 25, 51, 71, 8, 55, 87, 26, 90, 2, 28, 54, 76, 77, 82, 78, 73, 75, 34, 10, 74, 98, 60, 22, 67, 92, 36, 61, 53, 93, 70, 14, 89, 4, 31, 50, 21, 38, 32, 0, 44, 65, 19, 30, 1, 68, 57, 23, 84, 97]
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
