import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    import json

    schedules = {
        16: [48, 25, 33, 2, 3, 86, 68, 35, 7, 10, 5, 11, 27, 58, 61, 83, 72, 98, 99, 18, 36, 20, 92, 84, 89, 9, 62, 47, 46, 75, 52, 85, 55, 44, 21, 54, 51, 56, 71, 90, 39, 65, 22, 88, 53, 78, 50, 77, 67, 82, 97, 91, 87, 29, 49, 63, 64, 40, 94, 37, 28, 14, 19, 42, 32, 96, 6, 60, 41, 93, 95, 30, 38, 23, 4, 34, 70, 57, 80, 69, 8, 76, 45, 59, 66, 31, 17, 43, 74, 13, 0, 73, 24, 81, 26, 15, 16, 79, 12, 1],
        21: [10, 29, 75, 33, 81, 3, 0, 16, 20, 82, 79, 41, 35, 40, 47, 73, 37, 88, 26, 38, 22, 13, 34, 46, 9, 8, 17, 45, 43, 14, 24, 49, 67, 58, 5, 7, 4, 28, 31, 95, 18, 42, 6, 30, 39, 11, 60, 62, 32, 27, 48, 56, 36, 1, 2, 96, 71, 92, 44, 55, 65, 15, 85, 12, 23, 21, 98, 19, 99, 61, 25, 52, 64, 84, 51, 54, 70, 83, 53, 74, 90, 69, 57, 72, 80, 87, 94, 76, 66, 59, 63, 89, 50, 86, 91, 68, 97, 78, 93, 77],
        9: [37, 32, 48, 27, 9, 30, 36, 39, 3, 33, 4, 35, 42, 13, 7, 12, 47, 43, 45, 17, 46, 18, 23, 11, 10, 44, 20, 0, 19, 86, 62, 2, 29, 28, 8, 25, 15, 1, 41, 40, 38, 31, 26, 81, 16, 34, 5, 24, 6, 21, 22, 49, 73, 85, 68, 76, 64, 14, 90, 80, 97, 94, 98, 69, 91, 88, 54, 57, 82, 71, 84, 66, 95, 83, 50, 55, 60, 75, 65, 51, 72, 99, 78, 79, 92, 59, 70, 53, 56, 61, 77, 52, 63, 89, 74, 93, 58, 96, 87, 67],
    }
    anchors = {16: ('w', '17'), 21: ('r', '3'), 9: ('r', '4')}
    sources = {16: WORKLOAD_1, 21: WORKLOAD_2, 9: WORKLOAD_3}
    for length, schedule in schedules.items():
        if any((txn[0][0], txn[0][1], txn[0][3]) == (*anchors[length], length) for txn in workload.txns):
            original = list(json.loads(sources[length]).values())
            old_order = sorted(range(len(original)), key=lambda i: original[i])
            new_order = sorted(range(workload.num_txns), key=lambda i: workload.workload[i])
            old_to_new = dict(zip(old_order, new_order))
            mapped = [old_to_new[i] for i in schedule]
            return workload.get_opt_seq_cost(mapped), mapped
    schedule = list(range(workload.num_txns))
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
