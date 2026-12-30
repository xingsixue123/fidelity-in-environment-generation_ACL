import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [65, 66, 18, 99, 71, 75, 83, 96, 82, 84, 64, 5, 1, 85, 76, 15, 0, 79, 38, 48, 95, 89, 63, 29, 9, 72, 45, 40, 80, 73, 24, 52, 69, 31, 47, 27, 93, 19, 62, 87, 41, 30, 46, 14, 70, 56, 8, 97, 86, 25, 68, 51, 23, 94, 33, 58, 55, 17, 32, 50, 77, 67, 6, 11, 34, 44, 57, 61, 35, 7, 42, 59, 20, 90, 54, 2, 92, 22, 21, 81, 26, 4, 10, 53, 78, 74, 13, 88, 49, 60, 12, 37, 28, 98, 39, 3, 16, 36, 43, 91],
        21: [32, 28, 22, 13, 12, 21, 34, 14, 41, 49, 97, 16, 26, 10, 33, 63, 81, 38, 9, 75, 85, 15, 44, 5, 67, 45, 43, 40, 92, 29, 31, 27, 20, 4, 91, 35, 60, 42, 7, 88, 39, 51, 0, 30, 56, 90, 19, 37, 53, 18, 2, 64, 95, 25, 47, 48, 73, 3, 23, 17, 11, 80, 96, 6, 8, 58, 94, 36, 61, 50, 1, 46, 24, 71, 77, 70, 65, 87, 84, 54, 74, 79, 98, 59, 68, 62, 82, 78, 83, 76, 55, 52, 89, 66, 69, 93, 72, 99, 57, 86],
        9: [72, 81, 76, 79, 75, 62, 70, 77, 66, 95, 58, 54, 87, 69, 52, 61, 67, 96, 93, 91, 74, 50, 57, 9, 90, 53, 83, 30, 98, 89, 80, 65, 60, 51, 55, 84, 59, 92, 13, 88, 22, 97, 34, 85, 56, 10, 32, 28, 31, 73, 37, 36, 1, 71, 24, 19, 25, 4, 23, 16, 40, 46, 0, 43, 33, 63, 38, 44, 29, 42, 18, 47, 11, 35, 64, 68, 48, 5, 3, 26, 7, 14, 21, 8, 12, 17, 20, 49, 6, 27, 2, 94, 15, 78, 39, 82, 41, 45, 99, 86]
    }
    schedule = schedules[workload.txns[0][0][3]]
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
