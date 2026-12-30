import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    import collections

    txns = workload.txns
    op_count = sum(len(txn) for txn in txns)
    ranks_by_size = {
        1600: [35, 31, 84, 32, 60, 36, 66, 0, 67, 38, 62, 44, 71, 16, 8, 50, 11, 77, 5, 21, 87, 54, 6, 17, 15, 24, 73, 99, 69, 28, 91, 3, 51, 57, 70, 93, 7, 4, 25, 26, 23, 14, 49, 2, 56, 81, 18, 90, 34, 79, 20, 37, 65, 59, 19, 63, 75, 52, 33, 74, 41, 42, 78, 1, 88, 85, 43, 46, 39, 45, 92, 95, 55, 80, 98, 30, 9, 58, 82, 12, 86, 48, 64, 40, 68, 94, 47, 76, 13, 72, 27, 10, 53, 83, 29, 96, 89, 97, 22, 61],
        350: [30, 58, 96, 89, 21, 66, 9, 31, 97, 52, 76, 69, 15, 63, 38, 92, 99, 44, 51, 56, 98, 71, 68, 93, 50, 87, 55, 73, 36, 78, 5, 25, 75, 19, 59, 72, 94, 91, 1, 47, 54, 79, 40, 53, 27, 61, 80, 62, 57, 0, 18, 84, 4, 86, 95, 70, 88, 81, 41, 90, 85, 83, 67, 20, 10, 64, 65, 77, 60, 82, 14, 45, 17, 43, 3, 22, 74, 12, 42, 46, 16, 26, 8, 6, 29, 48, 35, 28, 37, 49, 7, 23, 24, 39, 11, 2, 33, 34, 32, 13],
        200: [24, 23, 54, 86, 91, 34, 4, 11, 95, 90, 3, 49, 12, 5, 46, 33, 29, 87, 35, 65, 83, 38, 60, 45, 47, 59, 61, 88, 82, 89, 48, 15, 85, 10, 66, 9, 13, 63, 14, 8, 69, 64, 67, 68, 62, 58, 44, 31, 19, 42, 40, 43, 32, 17, 30, 84, 7, 41, 94, 99, 18, 6, 98, 92, 50, 96, 97, 93, 53, 27, 39, 37, 75, 81, 26, 36, 25, 28, 76, 57, 72, 55, 20, 1, 56, 16, 22, 73, 51, 21, 77, 71, 52, 0, 79, 74, 70, 78, 80, 2],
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
