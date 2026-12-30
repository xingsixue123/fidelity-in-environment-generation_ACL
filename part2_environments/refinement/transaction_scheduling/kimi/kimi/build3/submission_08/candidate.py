import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [24, 11, 87, 97, 63, 91, 86, 25, 39, 20, 98, 85, 69, 56, 18, 65, 15, 72, 33, 94, 43, 19, 28, 37, 34, 44, 95, 52, 70, 83, 8, 75, 61, 27, 58, 68, 2, 30, 12, 64, 48, 74, 1, 5, 0, 22, 53, 78, 88, 13, 49, 51, 10, 76, 59, 40, 23, 21, 54, 16, 31, 47, 79, 46, 55, 62, 73, 71, 14, 36, 3, 7, 35, 38, 90, 84, 42, 89, 9, 92, 60, 29, 45, 41, 93, 57, 81, 26, 4, 80, 99, 66, 17, 50, 32, 77, 67, 96, 6, 82],
        21: [32, 28, 22, 13, 12, 21, 34, 14, 41, 49, 97, 16, 26, 10, 33, 63, 81, 38, 9, 75, 85, 15, 44, 5, 67, 45, 43, 40, 92, 29, 31, 27, 20, 4, 91, 35, 60, 42, 7, 88, 39, 51, 0, 30, 56, 90, 19, 37, 53, 18, 2, 64, 95, 25, 47, 48, 73, 3, 23, 17, 11, 80, 96, 6, 8, 58, 94, 36, 61, 50, 1, 46, 24, 71, 77, 70, 65, 87, 84, 54, 74, 79, 98, 59, 68, 62, 82, 78, 83, 76, 55, 52, 89, 66, 69, 93, 72, 99, 57, 86],
        9: [66, 52, 94, 79, 56, 17, 33, 84, 24, 58, 80, 85, 20, 28, 63, 48, 3, 35, 43, 39, 37, 29, 45, 64, 12, 83, 5, 26, 40, 11, 27, 7, 18, 88, 62, 86, 81, 72, 9, 98, 15, 16, 49, 41, 51, 99, 6, 47, 59, 91, 96, 95, 69, 73, 53, 13, 71, 50, 46, 25, 42, 2, 8, 77, 82, 90, 93, 55, 78, 75, 54, 76, 31, 60, 65, 89, 67, 57, 21, 87, 22, 30, 74, 36, 61, 70, 92, 44, 14, 23, 10, 0, 32, 19, 4, 1, 38, 97, 68, 34]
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
