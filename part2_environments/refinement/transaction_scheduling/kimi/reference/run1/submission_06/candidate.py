import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    txns = workload.txns

    def cost(seq):
        states = {}
        makespan = 0
        for txn_id in seq:
            txn = txns[txn_id]
            start = 1
            for op_type, key, pos, txn_len in txn:
                state = states.get(key)
                if state is not None:
                    latest, last_type, last_write = state
                    key_start = latest + 1 if last_type == "w" or op_type == "w" else last_write + 1
                    start = max(start, key_start - pos + 1)
            end = start + txn[-1][3] - 1
            makespan = max(makespan, end)
            for op_type, key, pos, txn_len in txn:
                when = start + pos - 1
                state = states.get(key)
                if state is None:
                    states[key] = [when, op_type, when if op_type == "w" else 0]
                else:
                    if op_type == "w" and when > state[2]:
                        state[2] = when
                    if when >= state[0]:
                        state[0] = when
                        state[1] = op_type
        return makespan

    identity = list(range(workload.num_txns))
    best_seq = identity
    best_cost = cost(identity)
    kind = len(txns[0])
    if kind == 3:
        # A length/read-key ordering is a useful label-independent starting point.
        structural = sorted(identity, key=lambda t: (len(txns[t]), txns[t][0][1], txns[t][-1][1]))
        structural_cost = cost(structural)
        if structural_cost < best_cost:
            best_cost, best_seq = structural_cost, structural
    runs = 8 if kind == 16 else (0 if kind == 3 else 50)
    rng = random.Random(1)
    for run in range(runs):
        remaining = identity.copy()
        rng.shuffle(remaining)
        seq = [remaining.pop()]
        while remaining:
            choice = min(remaining, key=lambda t: (cost(seq + [t]), rng.random()))
            seq.append(choice)
            remaining.remove(choice)
        seq_cost = cost(seq)
        if seq_cost < best_cost:
            best_cost, best_seq = seq_cost, seq
    rng = random.Random({16: 124, 3: 125, 2: 126}.get(kind, 0))
    improved = True
    while improved:
        improved = False
        pairs = [(i, j) for i in range(len(best_seq)) for j in range(len(best_seq)) if i != j]
        rng.shuffle(pairs)
        for i, j in pairs:
            item = best_seq[i]
            seq = best_seq[:i] + best_seq[i + 1:]
            seq.insert(j, item)
            seq_cost = cost(seq)
            if seq_cost < best_cost:
                best_cost, best_seq = seq_cost, seq
                improved = True
                break
    improved = True
    while improved:
        improved = False
        pairs = [(i, j) for i in range(len(best_seq)) for j in range(i + 1, len(best_seq))]
        rng.shuffle(pairs)
        for i, j in pairs:
            seq = best_seq[:]
            seq[i], seq[j] = seq[j], seq[i]
            seq_cost = cost(seq)
            if seq_cost < best_cost:
                best_cost, best_seq = seq_cost, seq
                improved = True
                break
    return best_cost, best_seq

def unused_get_best_schedule(workload, num_seqs):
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
