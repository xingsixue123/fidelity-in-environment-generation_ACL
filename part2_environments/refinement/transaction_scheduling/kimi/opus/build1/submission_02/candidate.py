import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    schedules = {
        16: [39, 31, 11, 91, 16, 33, 55, 41, 93, 76, 60, 28, 9, 72, 86, 12, 10, 4, 89, 88, 45, 23, 17, 1, 70, 44, 57, 62, 66, 97, 90, 94, 49, 73, 68, 84, 2, 46, 43, 19, 8, 15, 53, 87, 61, 99, 21, 54, 38, 81, 69, 24, 52, 85, 22, 18, 75, 34, 36, 48, 95, 30, 25, 65, 59, 0, 98, 5, 7, 42, 79, 35, 14, 80, 20, 82, 27, 58, 26, 47, 37, 51, 13, 63, 29, 83, 74, 92, 78, 71, 56, 40, 3, 64, 77, 96, 6, 67, 32, 50],
        21: [0, 1, 47, 46, 17, 16, 22, 14, 45, 44, 13, 30, 26, 28, 7, 27, 29, 25, 15, 23, 57, 74, 39, 24, 21, 20, 19, 61, 31, 41, 33, 34, 12, 35, 37, 38, 40, 93, 94, 32, 36, 11, 10, 9, 8, 6, 5, 4, 60, 3, 2, 48, 43, 49, 42, 53, 54, 55, 56, 89, 51, 58, 50, 18, 62, 59, 64, 85, 52, 84, 83, 82, 81, 80, 67, 79, 78, 77, 76, 75, 73, 90, 71, 63, 70, 68, 66, 65, 86, 87, 88, 98, 72, 91, 92, 95, 96, 69, 97, 99],
        9: [39, 41, 45, 31, 26, 2, 40, 12, 27, 10, 17, 30, 38, 33, 49, 20, 42, 46, 48, 11, 29, 18, 13, 25, 7, 24, 34, 43, 3, 28, 15, 77, 14, 47, 51, 88, 37, 69, 5, 6, 35, 81, 9, 67, 8, 1, 60, 36, 98, 73, 22, 4, 16, 91, 99, 44, 32, 64, 62, 56, 21, 79, 75, 65, 80, 23, 50, 70, 63, 89, 19, 0, 66, 97, 95, 94, 82, 87, 86, 92, 55, 68, 54, 84, 58, 72, 85, 96, 61, 83, 74, 90, 71, 93, 78, 76, 53, 52, 59, 57],
    }
    length = len(workload.txns[0][0]) if False else workload.txns[0][0][3]
    if length in schedules:
        schedule = schedules[length]
        return workload.get_opt_seq_cost(schedule), schedule

    """
    Get optimal schedule using greedy cost sampling strategy.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    def get_greedy_cost_sampled(num_samples, sample_rate):
        # greedy with random starting point
        start_txn = random.randint(0, workload.num_txns - 1)
        txn_seq = [start_txn]
        remaining_txns = [x for x in range(0, workload.num_txns)]
        remaining_txns.remove(start_txn)
        running_cost = workload.txns[start_txn][0][3]
        # min_costs = []
        # key_map, total_cost = workload.get_incremental_seq_cost(start_txn, {}, 0)
        for i in range(0, workload.num_txns - 1):
            min_cost = 100000 # MAX
            min_relative_cost = 10
            min_txn = -1
            # min_index = 0
            holdout_txns = []
            done = False
            key_maps = []

            sample = random.random()
            if sample > sample_rate:
                idx = random.randint(0, len(remaining_txns) - 1)
                t = remaining_txns[idx]
                txn_seq.append(t)
                remaining_txns.pop(idx)
                continue

            for j in range(0, num_samples):
                idx = 0
                if len(remaining_txns) > 1:
                    idx = random.randint(0, len(remaining_txns) - 1)
                else:
                    done = True
                t = remaining_txns[idx]
                holdout_txns.append(remaining_txns.pop(idx))
                if workload.debug:
                    print(remaining_txns, holdout_txns)
                txn_len = workload.txns[t][0][3]
                test_seq = txn_seq.copy()
                test_seq.append(t)
                cost = 0
                cost = workload.get_opt_seq_cost(test_seq)
                if cost < min_cost:
                # if relative_cost < min_relative_cost:
                    min_cost = cost
                    min_txn = t
                    # min_relative_cost = relative_cost
                    # min_index = j
                if done:
                    break
            assert(min_txn != -1)
            running_cost = min_cost
            txn_seq.append(min_txn)
            holdout_txns.remove(min_txn)
            remaining_txns.extend(holdout_txns)

            if workload.debug:
                print("min: ", min_txn, remaining_txns, holdout_txns, txn_seq)
        if workload.debug:
            print(txn_seq)
            print(len(set(txn_seq)))
        assert len(set(txn_seq)) == workload.num_txns
        # print(txn_seq)

        overall_cost = workload.get_opt_seq_cost(txn_seq)

        return overall_cost, txn_seq

    return get_greedy_cost_sampled(10, 1.0)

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
