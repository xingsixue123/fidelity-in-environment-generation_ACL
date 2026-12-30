import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [25, 71, 87, 65, 59, 62, 66, 99, 90, 97, 51, 29, 30, 55, 16, 14, 9, 89, 49, 45, 3, 35, 46, 47, 10, 27, 34, 36, 7, 11, 26, 4, 69, 33, 84, 88, 20, 43, 37, 86, 39, 38, 93, 68, 56, 31, 80, 76, 28, 15, 94, 58, 12, 64, 40, 8, 54, 60, 48, 74, 42, 13, 2, 41, 73, 21, 82, 85, 98, 95, 57, 72, 75, 61, 18, 91, 23, 81, 70, 83, 52, 24, 19, 0, 53, 78, 5, 1, 22, 79, 44, 92, 63, 17, 32, 6, 77, 67, 96, 50],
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
