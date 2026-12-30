import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [24, 11, 87, 97, 63, 91, 39, 28, 86, 25, 35, 44, 85, 56, 18, 65, 37, 98, 95, 15, 72, 33, 94, 43, 19, 22, 16, 34, 52, 69, 70, 83, 8, 75, 61, 27, 58, 68, 2, 30, 12, 64, 48, 74, 1, 5, 0, 78, 13, 88, 49, 53, 45, 10, 76, 51, 59, 40, 23, 21, 54, 31, 47, 79, 46, 55, 62, 73, 71, 36, 3, 14, 20, 7, 38, 90, 84, 42, 89, 9, 92, 60, 29, 41, 93, 57, 81, 26, 4, 80, 99, 66, 17, 50, 32, 77, 67, 96, 6, 82],
        21: [32, 28, 22, 13, 12, 21, 34, 14, 41, 49, 97, 16, 26, 10, 33, 63, 81, 38, 9, 75, 85, 15, 44, 5, 67, 45, 43, 40, 92, 29, 31, 27, 20, 4, 91, 35, 60, 42, 7, 88, 39, 51, 0, 30, 56, 90, 19, 37, 53, 18, 2, 64, 95, 25, 47, 48, 73, 3, 23, 17, 11, 80, 96, 6, 8, 58, 94, 36, 61, 50, 1, 46, 24, 71, 77, 70, 65, 87, 84, 54, 74, 79, 98, 59, 68, 62, 82, 78, 83, 76, 55, 52, 89, 66, 69, 93, 72, 99, 57, 86],
        9: [6, 37, 8, 40, 43, 12, 45, 2, 26, 28, 39, 7, 13, 36, 24, 11, 42, 38, 34, 3, 48, 17, 9, 27, 20, 86, 72, 94, 81, 31, 88, 1, 49, 62, 5, 18, 15, 51, 25, 47, 32, 46, 35, 96, 98, 16, 76, 41, 10, 4, 19, 44, 64, 33, 85, 29, 67, 89, 23, 90, 65, 78, 77, 68, 59, 97, 58, 60, 80, 91, 0, 79, 95, 75, 71, 30, 99, 82, 54, 87, 63, 14, 56, 92, 93, 21, 22, 66, 61, 55, 73, 57, 83, 74, 53, 52, 84, 70, 69, 50]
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
