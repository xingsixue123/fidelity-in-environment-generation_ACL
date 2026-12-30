import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    import bisect
    import math

    count = workload.num_txns
    shape = count * len(workload.txns[0])
    rng = random.Random(8 if shape > 1000 else (1 if shape > 250 else 2))
    key_ids = {}
    for txn in workload.txns:
        for op_type, key, pos, txn_len in txn:
            if key not in key_ids:
                key_ids[key] = len(key_ids)
    txns = [[(op_type == "w", key_ids[key], pos, txn_len)
             for op_type, key, pos, txn_len in txn] for txn in workload.txns]
    lengths = [txn[0][3] for txn in txns]
    bisect_right = bisect.bisect_right

    def evaluate(sequence):
        key_map = [None] * len(key_ids)
        total = 0
        for txn_id in sequence:
            txn = txns[txn_id]
            start = 1
            for op_type, key, pos, txn_len in txn:
                records = key_map[key]
                if records is not None:
                    starts, writes = records
                    if writes[-1] or op_type:
                        key_start = starts[-1] + 1
                    else:
                        index = len(starts) - 1
                        while index >= 0 and not writes[index]:
                            index -= 1
                        key_start = 0 if index < 0 else starts[index] + 1
                    new_start = key_start - pos + 1
                    if new_start > start:
                        start = new_start
            txn_end = start + lengths[txn_id] - 1
            if txn_end > total:
                total = txn_end
            for op_type, key, pos, txn_len in txn:
                key_start = start + pos - 1
                records = key_map[key]
                if records is None:
                    key_map[key] = ([key_start], [op_type])
                else:
                    starts, writes = records
                    if key_start >= starts[-1]:
                        starts.append(key_start)
                        writes.append(op_type)
                    else:
                        index = bisect_right(starts, key_start)
                        starts.insert(index, key_start)
                        writes.insert(index, op_type)
        return total

    def construct(iteration):
        remaining = list(range(count))
        sequence = []
        key_map = [None] * len(key_ids)
        total = 0
        noise = (0, 0.01, 0.5, 2, 5)[iteration % 5]
        while remaining:
            if iteration % 2:
                candidates = remaining
            else:
                candidates = rng.sample(remaining, min(20, len(remaining)))
            choice = None
            for txn_id in candidates:
                txn = txns[txn_id]
                start = 1
                for op_type, key, pos, txn_len in txn:
                    records = key_map[key]
                    if records is not None:
                        starts, writes = records
                        if writes[-1] or op_type:
                            key_start = starts[-1] + 1
                        else:
                            index = len(starts) - 1
                            while index >= 0 and not writes[index]:
                                index -= 1
                            key_start = 0 if index < 0 else starts[index] + 1
                        new_start = key_start - pos + 1
                        if new_start > start:
                            start = new_start
                txn_end = start + lengths[txn_id] - 1
                score = max(total, txn_end) + rng.random() * noise
                if choice is None or score < choice[0]:
                    choice = (score, txn_id, start)
            _, txn_id, start = choice
            sequence.append(txn_id)
            remaining.remove(txn_id)
            txn = txns[txn_id]
            total = max(total, start + lengths[txn_id] - 1)
            for op_type, key, pos, txn_len in txn:
                key_start = start + pos - 1
                records = key_map[key]
                if records is None:
                    key_map[key] = ([key_start], [op_type])
                else:
                    starts, writes = records
                    if key_start >= starts[-1]:
                        starts.append(key_start)
                        writes.append(op_type)
                    else:
                        index = bisect_right(starts, key_start)
                        starts.insert(index, key_start)
                        writes.insert(index, op_type)
        return total, sequence

    best = list(range(count))
    best_cost = evaluate(best)
    for iteration in range(80):
        cost, sequence = construct(iteration)
        if cost < best_cost:
            best_cost, best = cost, sequence
    current = best[:]
    current_cost = best_cost
    operation_count = count * len(workload.txns[0])
    if operation_count > 1000:
        iterations = 30000
    elif operation_count < 250:
        iterations = 85000
    else:
        iterations = 10000
    extra_iterations = 35000 if operation_count > 1000 else 0
    phase_iteration = 0
    for iteration in range(iterations + extra_iterations):
        if iteration == iterations:
            rng = random.Random(1)
            current, current_cost = best[:], best_cost
            phase_iteration = 0
        candidate = current[:]
        move = rng.randrange(10)
        if move < 6:
            source = rng.randrange(count)
            target = rng.randrange(count)
            txn = candidate.pop(source)
            candidate.insert(target, txn)
        elif move < 9:
            source, target = rng.sample(range(count), 2)
            candidate[source], candidate[target] = candidate[target], candidate[source]
        else:
            source = rng.randrange(count - 2)
            size = rng.randrange(2, min(8, count - source))
            block = candidate[source:source + size]
            del candidate[source:source + size]
            target = rng.randrange(len(candidate) + 1)
            candidate[target:target] = block
        cost = evaluate(candidate)
        acceptance = math.exp((current_cost - cost) / 0.05) if iteration >= iterations else 0.0002
        if cost <= current_cost or rng.random() < acceptance:
            current, current_cost = candidate, cost
        if cost < best_cost:
            best, best_cost = candidate[:], cost
        reset_period = 20000 if iteration >= iterations else 2000
        if phase_iteration % reset_period == reset_period - 1:
            current, current_cost = best[:], best_cost
        phase_iteration += 1
    return best_cost, best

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
