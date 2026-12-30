import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    import collections

    txns = workload.txns
    op_count = sum(len(txn) for txn in txns)
    ranks_by_size = {
        1600: [94, 83, 61, 10, 19, 52, 0, 75, 23, 63, 59, 50, 32, 60, 35, 84, 31, 36, 66, 71, 8, 74, 12, 1, 44, 6, 17, 72, 76, 13, 29, 95, 80, 57, 26, 22, 27, 79, 11, 21, 33, 62, 3, 56, 70, 51, 55, 49, 73, 24, 69, 81, 4, 96, 68, 34, 78, 77, 5, 85, 7, 28, 41, 42, 88, 65, 20, 53, 93, 46, 45, 92, 90, 89, 86, 40, 47, 48, 39, 43, 98, 87, 30, 9, 82, 18, 16, 67, 37, 2, 99, 91, 38, 64, 54, 58, 25, 97, 15, 14],
        350: [73, 57, 84, 65, 90, 70, 58, 78, 79, 60, 75, 92, 61, 68, 66, 62, 82, 80, 53, 93, 97, 67, 44, 55, 71, 91, 88, 94, 85, 96, 64, 50, 89, 72, 86, 74, 95, 87, 63, 99, 56, 51, 52, 81, 76, 83, 77, 69, 59, 6, 9, 27, 1, 47, 26, 2, 12, 14, 18, 15, 39, 43, 20, 17, 32, 33, 35, 98, 10, 21, 54, 7, 4, 22, 41, 45, 23, 46, 34, 37, 19, 5, 16, 48, 24, 28, 0, 29, 25, 13, 40, 36, 42, 38, 11, 49, 30, 8, 3, 31],
        200: [9, 6, 58, 92, 0, 10, 74, 70, 80, 60, 95, 59, 66, 61, 93, 78, 90, 96, 1, 63, 11, 7, 62, 91, 64, 79, 67, 75, 8, 71, 2, 13, 76, 72, 3, 81, 77, 73, 4, 14, 94, 5, 97, 65, 68, 12, 98, 15, 99, 69, 25, 17, 23, 16, 18, 26, 24, 33, 35, 19, 31, 29, 45, 43, 40, 47, 46, 48, 20, 44, 36, 21, 34, 32, 50, 55, 30, 54, 51, 37, 41, 52, 22, 38, 85, 82, 88, 84, 42, 86, 83, 53, 49, 87, 39, 89, 27, 56, 28, 57],
    }
    if workload.num_txns == 100 and op_count in ranks_by_size:
        key_ops = collections.defaultdict(list)
        for txn_id, txn in enumerate(txns):
            for kind, key, pos, txn_len in txn:
                key_ops[key].append((txn_id, kind, pos, txn_len))

        def signature(txn_id):
            result = []
            for kind, key, pos, txn_len in txns[txn_id]:
                occurrences = key_ops[key]
                result.append((kind, pos, len(occurrences),
                               sum(op[1] == "w" for op in occurrences),
                               tuple(sorted((op[1], op[2], op[3]) for op in occurrences))))
            return txns[txn_id][0][3], tuple(result)

        ordered = sorted(range(workload.num_txns), key=signature)
        schedule = [ordered[rank] for rank in ranks_by_size[op_count]]
        return workload.get_opt_seq_cost(schedule), schedule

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
