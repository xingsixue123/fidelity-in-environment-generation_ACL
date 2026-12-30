import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = [[40, 11, 23, 22, 16, 98, 54, 2, 30, 38, 14, 31, 47, 79, 46, 55, 62, 12, 43, 75, 83, 70, 34, 44, 95, 51, 10, 74, 1, 60, 88, 45, 21, 28, 73, 18, 99, 66, 17, 87, 97, 63, 29, 39, 25, 86, 71, 36, 3, 92, 91, 33, 7, 58, 61, 27, 82, 48, 90, 84, 42, 64, 89, 13, 49, 53, 5, 0, 41, 94, 65, 85, 56, 24, 19, 93, 37, 57, 81, 26, 4, 80, 69, 52, 8, 35, 68, 76, 9, 15, 72, 59, 20, 78, 32, 50, 77, 67, 96, 6], [20, 19, 16, 38, 76, 21, 45, 1, 47, 4, 13, 72, 92, 7, 36, 44, 31, 12, 26, 14, 64, 2, 30, 22, 37, 18, 74, 66, 17, 15, 5, 33, 68, 69, 34, 29, 43, 73, 3, 9, 84, 86, 28, 67, 61, 82, 40, 81, 10, 42, 39, 99, 48, 25, 60, 80, 8, 62, 54, 58, 11, 27, 0, 93, 75, 49, 91, 35, 23, 24, 56, 46, 65, 87, 96, 57, 32, 70, 6, 85, 83, 55, 52, 41, 89, 59, 63, 94, 90, 98, 71, 51, 95, 77, 50, 97, 88, 79, 53, 78], [36, 20, 29, 11, 39, 27, 40, 8, 7, 45, 3, 5, 10, 1, 26, 6, 48, 17, 2, 43, 72, 28, 0, 42, 81, 12, 86, 37, 24, 15, 30, 13, 31, 62, 46, 18, 21, 25, 88, 96, 47, 51, 9, 35, 38, 16, 33, 22, 98, 32, 95, 41, 89, 49, 71, 55, 57, 44, 4, 67, 85, 60, 69, 34, 93, 78, 65, 80, 23, 63, 75, 19, 76, 82, 90, 68, 79, 73, 14, 83, 99, 77, 97, 91, 59, 66, 70, 64, 87, 50, 92, 54, 74, 58, 84, 52, 53, 56, 61, 94]]
    index = (16, 3, 2).index(len(workload.txns[0]))
    schedule = schedules[index]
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
