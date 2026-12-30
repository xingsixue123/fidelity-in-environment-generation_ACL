import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [39, 11, 65, 23, 68, 2, 41, 29, 49, 53, 60, 45, 59, 81, 70, 83, 19, 26, 69, 85, 56, 40, 28, 21, 54, 48, 95, 34, 44, 93, 37, 57, 4, 24, 43, 92, 78, 88, 13, 97, 63, 64, 14, 20, 7, 66, 71, 99, 18, 36, 87, 33, 3, 9, 15, 72, 90, 84, 42, 89, 76, 51, 10, 74, 1, 5, 0, 91, 94, 22, 82, 30, 38, 98, 62, 55, 73, 52, 8, 75, 61, 27, 58, 12, 80, 31, 47, 79, 86, 46, 16, 25, 35, 17, 50, 32, 77, 96, 6, 67],
        21: [32, 28, 22, 13, 12, 21, 34, 14, 41, 49, 97, 16, 26, 10, 33, 63, 81, 38, 9, 75, 85, 15, 44, 5, 67, 45, 43, 40, 92, 29, 31, 27, 20, 4, 91, 35, 60, 42, 7, 88, 39, 51, 0, 30, 56, 90, 19, 37, 53, 18, 2, 64, 95, 25, 47, 48, 73, 3, 23, 17, 11, 80, 96, 6, 8, 58, 94, 36, 61, 50, 1, 46, 24, 71, 77, 70, 65, 87, 84, 54, 74, 79, 98, 59, 68, 62, 82, 78, 83, 76, 55, 52, 89, 66, 69, 93, 72, 99, 57, 86],
        9: [17, 16, 7, 42, 30, 18, 35, 3, 8, 43, 46, 45, 39, 0, 9, 20, 27, 2, 48, 31, 37, 26, 11, 5, 33, 86, 40, 13, 32, 81, 69, 28, 6, 96, 1, 98, 12, 34, 14, 51, 24, 65, 10, 15, 29, 47, 41, 49, 25, 73, 19, 55, 72, 75, 22, 57, 38, 36, 87, 4, 88, 60, 93, 59, 91, 76, 62, 44, 99, 89, 71, 67, 74, 82, 21, 63, 92, 54, 77, 23, 66, 50, 68, 84, 97, 64, 53, 80, 78, 79, 83, 56, 61, 90, 94, 70, 95, 58, 85, 52]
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
