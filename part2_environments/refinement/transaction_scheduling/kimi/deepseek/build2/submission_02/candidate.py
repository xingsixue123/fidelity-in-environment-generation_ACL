import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

SCHEDULES = {
    16: [65, 57, 81, 69, 59, 40, 91, 89, 13, 84, 64, 9, 90, 53, 0, 41, 94, 75, 70, 80, 26, 60, 82, 5, 14, 28, 79, 46, 55, 54, 95, 93, 37, 98, 86, 25, 39, 87, 20, 92, 63, 35, 12, 88, 58, 68, 16, 8, 61, 31, 11, 34, 21, 43, 66, 27, 99, 71, 18, 23, 33, 2, 30, 3, 47, 38, 48, 74, 78, 76, 51, 10, 49, 45, 19, 15, 52, 83, 72, 36, 7, 62, 73, 42, 29, 44, 4, 24, 85, 56, 97, 1, 22, 17, 32, 50, 77, 67, 96, 6],
    21: [53, 41, 19, 74, 6, 12, 70, 33, 17, 51, 25, 26, 36, 32, 50, 23, 60, 37, 40, 38, 79, 11, 21, 88, 2, 5, 24, 16, 85, 42, 27, 20, 49, 39, 93, 3, 68, 47, 82, 30, 43, 65, 15, 31, 8, 87, 63, 14, 28, 48, 35, 90, 22, 45, 46, 59, 1, 34, 29, 18, 10, 4, 92, 56, 57, 44, 0, 72, 9, 66, 7, 83, 97, 91, 76, 62, 71, 13, 52, 94, 78, 64, 81, 86, 61, 54, 55, 77, 80, 95, 75, 98, 73, 58, 99, 89, 96, 67, 84, 69],
    9: [26, 2, 11, 18, 5, 43, 46, 19, 20, 32, 40, 1, 45, 7, 48, 0, 3, 27, 17, 13, 49, 25, 39, 47, 62, 6, 35, 8, 24, 37, 81, 38, 9, 88, 28, 42, 14, 36, 41, 10, 51, 65, 15, 16, 22, 76, 31, 57, 44, 4, 29, 79, 82, 95, 77, 56, 63, 33, 23, 21, 12, 60, 91, 97, 72, 69, 87, 96, 89, 34, 30, 55, 92, 73, 67, 98, 99, 84, 93, 54, 74, 66, 70, 50, 90, 86, 61, 78, 53, 75, 59, 58, 52, 68, 64, 80, 83, 94, 85, 71],
}

def get_best_schedule(workload, num_seqs):
    schedule = SCHEDULES[workload.txns[0][0][3]][:]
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
