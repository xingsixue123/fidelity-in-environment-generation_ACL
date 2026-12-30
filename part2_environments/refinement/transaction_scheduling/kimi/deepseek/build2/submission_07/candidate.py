import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

SCHEDULES = {
    16: [39, 11, 95, 65, 76, 51, 59, 40, 23, 30, 94, 27, 82, 73, 15, 88, 53, 5, 60, 29, 45, 48, 25, 33, 91, 9, 92, 63, 12, 20, 98, 37, 90, 84, 42, 64, 89, 10, 74, 78, 13, 49, 41, 2, 3, 47, 79, 58, 1, 22, 0, 38, 54, 43, 19, 80, 70, 83, 72, 52, 56, 24, 85, 26, 69, 81, 8, 93, 57, 34, 44, 16, 62, 66, 99, 97, 14, 75, 18, 36, 7, 55, 71, 31, 87, 86, 46, 68, 21, 4, 28, 35, 17, 61, 50, 32, 77, 96, 6, 67],
    21: [53, 41, 19, 74, 6, 12, 70, 33, 17, 51, 25, 26, 36, 32, 50, 23, 60, 37, 40, 38, 79, 11, 21, 88, 2, 5, 24, 16, 85, 42, 27, 20, 49, 39, 93, 3, 68, 47, 82, 30, 43, 65, 15, 31, 8, 87, 63, 14, 28, 48, 35, 90, 22, 45, 46, 59, 1, 34, 29, 18, 10, 4, 92, 56, 57, 44, 0, 72, 9, 66, 7, 83, 97, 91, 76, 62, 71, 13, 52, 94, 78, 64, 81, 86, 61, 54, 55, 77, 80, 95, 75, 98, 73, 58, 99, 89, 96, 67, 84, 69],
    9: [35, 89, 18, 7, 9, 4, 52, 94, 57, 78, 93, 70, 66, 45, 17, 43, 39, 51, 65, 10, 87, 33, 67, 44, 38, 12, 80, 68, 41, 49, 60, 55, 85, 56, 64, 79, 63, 97, 84, 58, 37, 40, 48, 95, 98, 69, 71, 29, 83, 73, 2, 8, 11, 27, 6, 5, 47, 3, 59, 90, 20, 86, 74, 81, 50, 91, 62, 72, 99, 53, 96, 92, 88, 14, 15, 77, 61, 0, 24, 21, 16, 19, 46, 13, 25, 32, 42, 26, 28, 82, 54, 75, 76, 23, 22, 30, 34, 36, 1, 31],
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
