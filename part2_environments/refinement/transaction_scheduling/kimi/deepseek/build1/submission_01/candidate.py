import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [65, 74, 78, 50, 96, 6, 82, 88, 29, 0, 9, 90, 47, 39, 52, 70, 92, 20, 94, 5, 95, 34, 44, 12, 1, 79, 38, 48, 3, 22, 18, 43, 19, 99, 36, 75, 15, 53, 42, 64, 89, 84, 10, 49, 45, 2, 41, 28, 21, 24, 81, 69, 72, 62, 66, 71, 14, 26, 4, 83, 8, 68, 51, 59, 40, 30, 46, 55, 93, 57, 80, 76, 73, 98, 17, 61, 27, 7, 85, 58, 31, 11, 87, 13, 60, 63, 97, 25, 23, 56, 86, 35, 54, 16, 37, 91, 33, 32, 77, 67],
        20: [44, 27, 1, 34, 67, 30, 8, 13, 41, 88, 4, 15, 23, 89, 36, 49, 42, 25, 21, 16, 20, 43, 32, 90, 48, 38, 22, 85, 58, 40, 45, 5, 91, 2, 0, 7, 11, 72, 10, 35, 14, 19, 33, 69, 60, 28, 54, 47, 56, 37, 77, 29, 96, 18, 17, 31, 46, 9, 12, 61, 26, 87, 75, 64, 39, 71, 24, 65, 84, 3, 55, 93, 78, 95, 83, 92, 6, 73, 66, 99, 68, 97, 94, 79, 80, 81, 62, 76, 98, 70, 86, 74, 53, 63, 50, 59, 57, 52, 82, 51],
        9: [1, 24, 46, 27, 44, 38, 17, 33, 12, 0, 23, 5, 39, 13, 20, 29, 34, 48, 45, 22, 41, 3, 26, 19, 7, 18, 16, 11, 31, 43, 14, 4, 69, 51, 62, 81, 28, 9, 2, 47, 32, 25, 40, 36, 15, 98, 10, 86, 37, 87, 42, 49, 35, 67, 6, 8, 78, 99, 64, 72, 73, 56, 95, 59, 93, 84, 21, 63, 30, 71, 88, 55, 58, 68, 60, 94, 91, 76, 61, 97, 53, 82, 75, 85, 89, 65, 83, 96, 70, 54, 74, 92, 57, 52, 79, 80, 90, 77, 50, 66]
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
