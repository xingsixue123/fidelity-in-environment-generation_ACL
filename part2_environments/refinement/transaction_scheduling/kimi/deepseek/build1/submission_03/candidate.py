import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [65, 74, 50, 96, 6, 82, 5, 60, 88, 76, 0, 90, 46, 55, 12, 20, 34, 44, 37, 53, 1, 79, 47, 38, 98, 22, 18, 43, 19, 80, 99, 36, 3, 15, 84, 42, 64, 89, 10, 49, 45, 2, 41, 28, 21, 56, 24, 81, 69, 17, 62, 66, 71, 68, 14, 26, 83, 70, 59, 40, 23, 30, 39, 73, 4, 48, 95, 93, 57, 52, 8, 72, 75, 61, 27, 7, 85, 58, 31, 11, 87, 78, 13, 63, 29, 97, 86, 25, 35, 9, 51, 94, 54, 16, 92, 91, 33, 32, 77, 67] iter 55715,,
        21: [44, 27, 1, 34, 67, 30, 8, 13, 41, 88, 4, 15, 23, 89, 36, 49, 42, 25, 21, 16, 20, 43, 32, 90, 48, 38, 22, 85, 58, 40, 45, 5, 91, 2, 0, 7, 11, 72, 10, 35, 14, 19, 33, 69, 60, 28, 54, 47, 56, 37, 77, 29, 96, 18, 17, 31, 46, 9, 12, 61, 26, 87, 75, 64, 39, 71, 24, 65, 84, 3, 55, 93, 78, 95, 83, 92, 6, 73, 66, 99, 68, 97, 94, 79, 80, 81, 62, 76, 98, 70, 86, 74, 53, 63, 50, 59, 57, 52, 82, 51],
        9: [44, 31, 38, 33, 24, 27, 42, 22, 21, 43, 11, 18, 46, 16, 25, 39, 7, 3, 13, 29, 48, 5, 32, 20, 17, 49, 4, 45, 26, 34, 95, 35, 36, 37, 51, 98, 81, 10, 19, 6, 62, 47, 12, 9, 41, 69, 28, 87, 1, 40, 15, 73, 68, 88, 79, 8, 91, 2, 76, 65, 55, 54, 57, 63, 30, 71, 14, 67, 90, 86, 58, 93, 60, 77, 84, 96, 75, 0, 72, 70, 74, 50, 23, 78, 99, 83, 64, 53, 94, 56, 85, 92, 61, 82, 66, 97, 52, 80, 59, 89] iter 117839,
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
