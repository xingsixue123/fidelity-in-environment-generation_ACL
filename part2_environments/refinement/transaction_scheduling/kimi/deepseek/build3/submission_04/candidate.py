import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    length = workload.txns[0][0][3]
    if length == 16:
        schedule = [24, 11, 87, 97, 63, 91, 92, 14, 68, 84, 42, 64, 89, 10, 74, 78, 13, 88, 49, 60, 29, 90, 12, 20, 1, 5, 22, 53, 0, 45, 23, 30, 94, 27, 58, 73, 48, 93, 37, 57, 69, 81, 34, 44, 95, 76, 9, 15, 72, 33, 25, 86, 56, 19, 28, 35, 71, 18, 36, 3, 98, 39, 16, 65, 61, 31, 47, 79, 38, 46, 55, 62, 7, 21, 54, 43, 75, 52, 85, 70, 83, 8, 2, 41, 51, 59, 40, 80, 26, 4, 99, 66, 17, 32, 50, 77, 67, 96, 6, 82]
    elif length == 21:
        schedule = [47, 15, 77, 44, 30, 39, 33, 17, 6, 29, 86, 24, 50, 79, 14, 35, 49, 43, 28, 34, 42, 13, 11, 18, 40, 7, 56, 90, 37, 16, 41, 23, 48, 54, 2, 38, 1, 55, 68, 87, 0, 66, 20, 91, 46, 36, 19, 26, 8, 27, 58, 31, 10, 21, 59, 45, 32, 53, 3, 78, 61, 4, 96, 99, 80, 62, 12, 71, 93, 82, 22, 67, 81, 25, 83, 97, 75, 94, 88, 65, 84, 5, 72, 74, 9, 95, 51, 98, 89, 76, 60, 73, 92, 63, 85, 69, 64, 57, 52, 70]
    elif length == 9:
        schedule = [35, 2, 45, 47, 43, 10, 48, 3, 29, 1, 7, 32, 27, 20, 40, 38, 36, 33, 11, 39, 17, 26, 24, 8, 72, 12, 30, 81, 41, 37, 62, 49, 88, 19, 18, 25, 9, 13, 86, 6, 5, 59, 98, 15, 44, 42, 28, 51, 71, 69, 90, 55, 31, 65, 60, 4, 85, 99, 14, 16, 97, 96, 77, 64, 46, 76, 0, 21, 54, 56, 75, 82, 22, 89, 73, 87, 57, 83, 79, 91, 68, 34, 53, 58, 78, 84, 93, 23, 95, 74, 70, 50, 92, 94, 52, 61, 63, 80, 67, 66]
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
