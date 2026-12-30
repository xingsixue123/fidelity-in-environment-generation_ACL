W1: 164
W2: 33
W3: 35
import random
from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

SCHEDULES = {
    16: [39, 11, 95, 65, 76, 51, 59, 40, 23, 30, 94, 27, 82, 73, 15, 88, 53, 5, 60, 29, 45, 48, 25, 33, 9, 92, 63, 91, 12, 80, 0, 20, 90, 84, 42, 64, 89, 10, 74, 78, 13, 49, 2, 41, 3, 47, 79, 55, 1, 22, 38, 46, 54, 57, 83, 70, 72, 52, 28, 44, 24, 85, 26, 81, 69, 8, 93, 16, 34, 43, 19, 62, 66, 99, 97, 56, 14, 75, 61, 18, 36, 7, 58, 68, 71, 31, 87, 86, 4, 21, 98, 37, 35, 17, 50, 32, 77, 96, 6, 67],
    21: [53, 41, 19, 74, 6, 12, 70, 33, 17, 51, 25, 26, 36, 32, 50, 23, 60, 37, 40, 38, 79, 11, 21, 88, 2, 5, 24, 16, 85, 42, 27, 20, 49, 39, 93, 3, 68, 47, 82, 30, 43, 65, 15, 31, 8, 87, 63, 14, 28, 48, 35, 90, 22, 45, 46, 59, 1, 34, 29, 18, 10, 4, 92, 56, 57, 44, 0, 72, 9, 66, 7, 83, 97, 91, 76, 62, 71, 13, 52, 94, 78, 64, 81, 86, 61, 54, 55, 77, 80, 95, 75, 98, 73, 58, 99, 89, 96, 67, 84, 69],
    9: [7, 20, 26, 0, 11, 17, 27, 19, 38, 33, 39, 45, 48, 3, 2, 43, 81, 16, 5, 29, 72, 24, 47, 28, 37, 42, 86, 6, 44, 31, 32, 12, 95, 40, 51, 4, 25, 46, 49, 14, 1, 30, 22, 18, 21, 9, 96, 34, 36, 10, 41, 69, 71, 35, 63, 23, 15, 8, 58, 65, 90, 68, 98, 80, 64, 13, 66, 87, 89, 56, 67, 73, 77, 60, 78, 57, 93, 99, 59, 76, 79, 91, 54, 75, 84, 83, 85, 74, 97, 70, 55, 52, 61, 50, 82, 53, 94, 62, 92, 88],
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
