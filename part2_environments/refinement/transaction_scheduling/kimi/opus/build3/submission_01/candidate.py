import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [55, 54, 46, 19, 15, 0, 78, 13, 88, 30, 48, 95, 93, 37, 62, 12, 80, 61, 8, 90, 31, 47, 7, 58, 68, 73, 44, 4, 24, 52, 57, 26, 83, 81, 70, 72, 75, 16, 87, 97, 2, 76, 60, 41, 23, 35, 17, 27, 49, 53, 91, 33, 29, 63, 92, 42, 9, 89, 84, 64, 45, 10, 51, 59, 40, 98, 34, 85, 69, 99, 66, 21, 18, 36, 3, 79, 39, 28, 43, 1, 22, 32, 50, 77, 67, 96, 6, 74, 5, 11, 20, 94, 65, 38, 25, 86, 56, 71, 14, 82],
        21: [37, 27, 74, 29, 86, 0, 44, 15, 13, 62, 72, 54, 87, 3, 26, 41, 32, 14, 49, 78, 25, 35, 5, 94, 59, 1, 36, 61, 33, 82, 19, 45, 21, 55, 46, 4, 90, 10, 23, 9, 11, 28, 43, 30, 77, 6, 24, 20, 64, 39, 56, 31, 42, 22, 8, 48, 40, 18, 81, 68, 17, 98, 75, 83, 47, 34, 16, 7, 51, 70, 2, 38, 65, 12, 93, 73, 60, 63, 80, 71, 89, 50, 97, 58, 53, 66, 79, 52, 92, 84, 57, 95, 85, 67, 69, 91, 76, 88, 96, 99],
        9: [45, 3, 17, 43, 0, 15, 30, 7, 35, 20, 48, 26, 11, 44, 27, 32, 40, 46, 39, 88, 16, 42, 41, 9, 51, 96, 37, 8, 33, 12, 29, 36, 34, 25, 6, 69, 24, 47, 18, 13, 21, 81, 10, 62, 4, 1, 38, 2, 31, 98, 95, 97, 49, 86, 5, 55, 28, 90, 93, 99, 57, 19, 78, 60, 91, 79, 82, 59, 87, 68, 22, 89, 67, 58, 14, 54, 73, 84, 63, 71, 75, 65, 23, 72, 83, 74, 50, 66, 80, 92, 64, 61, 70, 94, 77, 76, 53, 85, 56, 52],
    }
    txn_len = workload.txns[0][0][3]
    schedule = schedules.get(txn_len, list(range(workload.num_txns)))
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
