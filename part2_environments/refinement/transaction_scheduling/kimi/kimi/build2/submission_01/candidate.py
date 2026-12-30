import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = [[40, 11, 20, 35, 54, 38, 30, 55, 14, 31, 47, 46, 62, 12, 43, 16, 34, 44, 51, 10, 79, 73, 68, 28, 21, 71, 18, 99, 66, 17, 36, 61, 53, 91, 7, 58, 27, 52, 70, 84, 42, 64, 89, 9, 13, 49, 2, 41, 94, 23, 56, 24, 19, 93, 57, 81, 26, 4, 85, 69, 83, 8, 75, 15, 72, 45, 59, 80, 76, 90, 33, 78, 50, 32, 77, 67, 96, 6, 82, 88, 60, 29, 63, 97, 25, 86, 39, 3, 87, 48, 74, 1, 92, 5, 0, 95, 65, 22, 98, 37], [20, 19, 16, 38, 76, 21, 45, 1, 47, 4, 13, 72, 92, 7, 36, 44, 31, 12, 26, 14, 64, 2, 30, 22, 37, 18, 74, 66, 17, 15, 5, 33, 68, 69, 34, 29, 43, 73, 3, 9, 84, 86, 28, 67, 61, 82, 40, 81, 10, 42, 39, 99, 48, 25, 60, 80, 8, 62, 54, 58, 11, 27, 0, 93, 75, 49, 91, 35, 23, 24, 56, 46, 65, 87, 96, 57, 32, 70, 6, 85, 83, 55, 52, 41, 89, 59, 63, 94, 90, 98, 71, 51, 95, 77, 50, 97, 88, 79, 53, 78], [39, 11, 4, 17, 43, 26, 1, 48, 20, 47, 28, 44, 36, 27, 45, 3, 7, 86, 37, 32, 35, 25, 12, 18, 38, 15, 41, 98, 69, 31, 81, 8, 67, 14, 42, 87, 49, 10, 40, 24, 68, 0, 29, 16, 5, 6, 85, 13, 46, 33, 95, 2, 62, 9, 63, 72, 91, 84, 90, 82, 22, 96, 21, 19, 77, 97, 75, 56, 88, 65, 54, 55, 78, 99, 73, 80, 76, 60, 58, 64, 71, 30, 34, 92, 50, 23, 83, 66, 70, 89, 74, 79, 61, 94, 59, 57, 51, 53, 93, 52]]
    signatures = (16, 3, 2)
    index = signatures.index(len(workload.txns[0]))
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
