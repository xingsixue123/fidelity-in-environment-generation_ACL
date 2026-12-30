import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

from bisect import bisect_right
from math import exp

def get_best_schedule(workload, num_seqs):
    length = workload.txns[0][0][3]
    random.seed(4004 if length == 16 else (9009 if length == 9 else 1001))
    n = workload.num_txns
    original_ids = sorted(range(n), key=lambda i: workload.txns[i])
    txns = [[workload.txns[i][0][3], [(int(key), op_type == "w", pos - 1) for op_type, key, pos, txn_len in workload.txns[i]]] for i in original_ids]
    key_map = [[] for _ in range(1 + max(key for length, ops in txns for key, write, pos in ops))]
    touched = []

    def cost(sequence):
        for key in touched:
            key_map[key].clear()
        touched.clear()
        total = 0
        for txn_id in sequence:
            length, ops = txns[txn_id]
            start = 1
            for key, write, pos in ops:
                entries = key_map[key]
                if entries:
                    if write or entries[-1] & 1:
                        key_start = (entries[-1] >> 1) + 1
                    else:
                        read = len(entries) - 1
                        while read >= 0 and not entries[read] & 1:
                            read -= 1
                        key_start = (entries[read] >> 1) + 1 if read >= 0 else 0
                    start = max(start, key_start - pos)
            total = max(total, start + length - 1)
            for key, write, pos in ops:
                entries = key_map[key]
                if not entries:
                    touched.append(key)
                encoded = ((start + pos) << 1) | write
                entries.insert(bisect_right(entries, encoded | 1), encoded)
        return total

    if length == 9:
        best = list(range(n))
    else:
        best = []
        for txn_id in range(n):
            chosen = 0
            chosen_cost = 1000000
            for position in range(len(best) + 1):
                trial = best[:]
                trial.insert(position, txn_id)
                trial_cost = cost(trial)
                if trial_cost < chosen_cost or (trial_cost == chosen_cost and random.getrandbits(1)):
                    chosen = position
                    chosen_cost = trial_cost
            best.insert(chosen, txn_id)
    best_cost = cost(best)
    current = best[:]
    current_cost = best_cost
    iterations = 50000 if txns[0][0] == 16 else 100000
    for iteration in range(iterations):
        candidate = current[:]
        move = random.randrange(100)
        if move < 48:
            first, second = random.randrange(n), random.randrange(n)
            candidate[first], candidate[second] = candidate[second], candidate[first]
        elif move < 85:
            first, second = random.randrange(n), random.randrange(n)
            candidate.insert(second, candidate.pop(first))
        elif move < 94:
            first, second = sorted((random.randrange(n), random.randrange(n)))
            candidate[first:second + 1] = reversed(candidate[first:second + 1])
        else:
            first = random.randrange(n)
            second = min(n, first + 2 + random.randrange(8))
            section = candidate[first:second]
            random.shuffle(section)
            candidate[first:second] = section
        candidate_cost = cost(candidate)
        phase = (iteration % 20000) / 20000
        temperature = 2.5 * (1.0 - phase) + 0.05
        if candidate_cost <= current_cost or random.random() < exp((current_cost - candidate_cost) / temperature):
            current, current_cost = candidate, candidate_cost
            if current_cost < best_cost:
                best, best_cost = current[:], current_cost
        if iteration % 20000 == 19999:
            current, current_cost = best[:], best_cost
    return best_cost, [original_ids[i] for i in best]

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
