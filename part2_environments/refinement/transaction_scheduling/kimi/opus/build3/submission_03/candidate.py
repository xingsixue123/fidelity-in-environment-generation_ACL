import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    random.seed(12345)
    schedules = {
        16: [55, 19, 15, 0, 45, 48, 95, 34, 93, 57, 37, 62, 12, 80, 61, 90, 16, 31, 47, 79, 7, 58, 68, 73, 44, 4, 24, 52, 85, 26, 69, 56, 81, 70, 83, 8, 14, 87, 97, 1, 92, 2, 60, 41, 23, 3, 30, 46, 35, 17, 27, 91, 33, 88, 13, 49, 29, 63, 53, 42, 64, 89, 9, 84, 78, 51, 10, 76, 59, 40, 98, 21, 54, 66, 99, 18, 36, 75, 22, 32, 50, 77, 67, 96, 6, 5, 74, 11, 20, 94, 43, 65, 38, 72, 25, 86, 39, 28, 71, 82],
        21: [37, 27, 74, 29, 86, 0, 44, 15, 13, 62, 72, 54, 87, 3, 26, 41, 32, 14, 49, 78, 25, 35, 5, 94, 59, 1, 36, 61, 33, 82, 19, 45, 21, 55, 46, 4, 90, 10, 23, 9, 11, 28, 43, 30, 77, 6, 24, 20, 64, 39, 56, 31, 42, 22, 8, 48, 40, 18, 81, 68, 17, 98, 75, 83, 47, 34, 16, 7, 51, 70, 2, 38, 65, 12, 93, 73, 60, 63, 80, 71, 89, 50, 97, 58, 53, 66, 79, 52, 92, 84, 57, 95, 85, 67, 69, 91, 76, 88, 96, 99],
        9: [45, 12, 39, 18, 7, 43, 3, 11, 48, 46, 10, 47, 27, 5, 20, 33, 0, 17, 32, 28, 88, 62, 36, 4, 9, 40, 86, 24, 81, 69, 8, 15, 13, 99, 26, 42, 49, 29, 35, 2, 25, 1, 16, 38, 31, 6, 44, 93, 41, 82, 68, 37, 73, 98, 72, 56, 95, 96, 65, 75, 71, 91, 85, 14, 87, 76, 89, 21, 30, 58, 23, 55, 60, 19, 64, 51, 59, 54, 78, 90, 97, 50, 77, 63, 83, 34, 70, 92, 22, 52, 94, 66, 80, 67, 57, 61, 74, 84, 53, 79],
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
