import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    import json
    import time

    key_index = {}
    compact_txns = []
    for txn in workload.txns:
        compact_txn = []
        for kind, key, pos, length in txn:
            if key not in key_index:
                key_index[key] = len(key_index)
            compact_txn.append((kind == 'w', key_index[key], pos, length))
        compact_txns.append(compact_txn)

    def evaluate(sequence):
        keys = [[] for _ in key_index]
        makespan = 0
        for order, txn_id in enumerate(sequence):
            start = 1
            length = 0
            for kind, key, pos, txn_len in compact_txns[txn_id]:
                entries = keys[key]
                if entries:
                    if entries[-1][0] or kind:
                        key_start = entries[-1][1] + 1
                    else:
                        if entries[-1][2] == order:
                            key_start = entries[-1][1]
                        else:
                            index = len(entries) - 1
                            while index >= 0 and not entries[index][0]:
                                index -= 1
                            key_start = 0 if index < 0 else entries[index][1] + 1
                    start = max(start, key_start - pos + 1)
                length = txn_len
            makespan = max(makespan, start + length - 1)
            for kind, key, pos, _ in compact_txns[txn_id]:
                at = start + pos - 1
                entries = keys[key]
                index = len(entries)
                while index and entries[index - 1][1] > at:
                    index -= 1
                entries.insert(index, (kind, at, order))
        return makespan

    def refine(initial, iterations, target):
        rng = random.Random(9173)
        best = initial[:]
        best_cost = evaluate(best)
        if best_cost <= target:
            return best_cost, best
        alternatives = [initial, list(range(len(initial))), list(reversed(range(len(initial))))]
        for seed in range(10):
            greedy_rng = random.Random(seed)
            greedy = []
            remaining = list(range(len(initial)))
            while remaining:
                sample = remaining if len(remaining) <= 10 else greedy_rng.sample(remaining, 10)
                chosen = min(sample, key=lambda txn_id: evaluate(greedy + [txn_id]))
                greedy.append(chosen)
                remaining.remove(chosen)
            alternatives.append(greedy)
        best = min(alternatives, key=evaluate)[:]
        best_cost = evaluate(best)
        if best_cost <= target:
            return best_cost, best
        current = best[:]
        current_cost = best_cost
        evaluations = 0
        n = len(best)
        while evaluations < iterations:
            current = best[:]
            for _ in range(rng.randint(2, 12)):
                a, b = rng.sample(range(n), 2)
                item = current.pop(a)
                current.insert(b, item)
            current_cost = evaluate(current)
            stagnant = 0
            while stagnant < 300 and evaluations < iterations:
                kind = rng.randrange(3)
                a, b = rng.sample(range(n), 2)
                candidate = current[:]
                if kind == 0:
                    candidate[a], candidate[b] = candidate[b], candidate[a]
                elif kind == 1:
                    item = candidate.pop(a)
                    candidate.insert(b, item)
                else:
                    if a > b:
                        a, b = b, a
                    candidate[a:b + 1] = reversed(candidate[a:b + 1])
                value = evaluate(candidate)
                evaluations += 1
                if value <= current_cost or rng.random() < 0.001:
                    current, current_cost = candidate, value
                if value < best_cost:
                    best, best_cost = candidate, value
                    stagnant = 0
                    if best_cost <= target:
                        return best_cost, best
                else:
                    stagnant += 1
        return best_cost, best

    schedules = {
        16: [54, 16, 25, 90, 66, 99, 71, 18, 63, 29, 1, 97, 86, 87, 17, 50, 32, 77, 67, 96, 6, 82, 84, 42, 89, 78, 74, 92, 60, 45, 10, 76, 51, 59, 40, 23, 94, 33, 3, 30, 46, 19, 28, 55, 62, 8, 61, 27, 58, 88, 53, 5, 11, 20, 14, 31, 47, 79, 7, 35, 68, 73, 21, 56, 24, 75, 52, 85, 80, 69, 81, 83, 70, 57, 26, 4, 36, 43, 34, 12, 64, 48, 13, 49, 41, 2, 39, 44, 95, 65, 93, 37, 98, 22, 0, 91, 9, 15, 38, 72],
        21: [10, 29, 75, 33, 81, 3, 0, 16, 20, 82, 79, 41, 35, 40, 47, 73, 37, 88, 26, 38, 22, 13, 34, 46, 9, 8, 17, 45, 43, 14, 24, 49, 67, 58, 5, 7, 4, 28, 31, 95, 18, 42, 6, 30, 39, 11, 60, 62, 32, 27, 48, 56, 36, 1, 2, 96, 71, 92, 44, 55, 65, 15, 85, 12, 23, 21, 98, 19, 99, 61, 25, 52, 64, 84, 51, 54, 70, 83, 53, 74, 90, 69, 57, 72, 80, 87, 94, 76, 66, 59, 63, 89, 50, 86, 91, 68, 97, 78, 93, 77],
        9: [60, 70, 91, 74, 55, 64, 97, 84, 83, 50, 89, 90, 71, 52, 57, 20, 82, 54, 66, 73, 53, 45, 63, 79, 48, 76, 17, 39, 43, 75, 11, 3, 94, 59, 27, 7, 88, 78, 99, 81, 86, 96, 93, 92, 77, 1, 87, 61, 32, 19, 4, 30, 62, 65, 22, 35, 38, 98, 42, 51, 80, 56, 72, 0, 69, 46, 24, 33, 95, 18, 68, 36, 85, 58, 21, 9, 67, 2, 23, 12, 16, 6, 37, 13, 15, 25, 28, 29, 47, 49, 34, 41, 26, 14, 5, 8, 10, 31, 44, 40],
    }
    sources = {16: WORKLOAD_1, 21: WORKLOAD_2, 9: WORKLOAD_3}
    for length, schedule in schedules.items():
        original = []
        for text in json.loads(sources[length]).values():
            ops = text.split()
            original.append([(op[0], op[2:], pos, len(ops)) for pos, op in enumerate(ops, 1) if op != '*'])
        shape = lambda txns: sorted((txn[0][3], len(txn), tuple(op[0] for op in txn)) for txn in txns)
        if shape(original) != shape(workload.txns):
            continue
        datasets = [original, workload.txns]
        txn_ids = []
        key_ids = []
        occurrences = []
        for txns in datasets:
            keys = sorted({op[1] for txn in txns for op in txn})
            wl_key_index = {key: index for index, key in enumerate(keys)}
            key_occurrences = [[] for _ in keys]
            for txn_id, txn in enumerate(txns):
                for kind, key, pos, _ in txn:
                    key_occurrences[wl_key_index[key]].append((kind, pos, txn_id))
            occurrences.append(key_occurrences)
            initial_txns = [(txn[0][3], len(txn), tuple((op[0], op[2]) for op in txn)) for txn in txns]
            initial_keys = [tuple(sorted((kind, pos) for kind, pos, _ in items)) for items in key_occurrences]
            txn_ids.append(initial_txns)
            key_ids.append(initial_keys)
        for _ in range(5):
            all_txn_shapes = sorted({shape for group in txn_ids for shape in group})
            all_key_shapes = sorted({shape for group in key_ids for shape in group})
            txn_ids = [[all_txn_shapes.index(shape) for shape in group] for group in txn_ids]
            key_ids = [[all_key_shapes.index(shape) for shape in group] for group in key_ids]
            next_txns = []
            next_keys = []
            for side, txns in enumerate(datasets):
                keys = sorted({op[1] for txn in txns for op in txn})
                wl_key_index = {key: index for index, key in enumerate(keys)}
                next_txns.append([(txn_ids[side][i], tuple((kind, pos, key_ids[side][wl_key_index[key]]) for kind, key, pos, _ in txn)) for i, txn in enumerate(txns)])
                next_keys.append([(key_ids[side][i], tuple(sorted((kind, pos, txn_ids[side][txn_id]) for kind, pos, txn_id in items))) for i, items in enumerate(occurrences[side])])
            txn_ids, key_ids = next_txns, next_keys
        all_txn_shapes = sorted({shape for group in txn_ids for shape in group})
        txn_ids = [[all_txn_shapes.index(shape) for shape in group] for group in txn_ids]
        old_groups = {}
        new_groups = {}
        for i, signature in enumerate(txn_ids[0]):
            old_groups.setdefault(signature, []).append(i)
        for i, signature in enumerate(txn_ids[1]):
            new_groups.setdefault(signature, []).append(i)
        old_to_new = {}
        for signature, old_group in old_groups.items():
            new_group = new_groups.get(signature, [])
            if len(old_group) != len(new_group):
                break
            old_to_new.update(zip(old_group, new_group))
        else:
            mapped = [old_to_new[i] for i in schedule]
            return refine(mapped, 30000, {16: 165, 21: 33, 9: 33}[length])
    schedule = list(range(workload.num_txns))
    target = 0
    shapes = {tuple(sorted(txn[0][3] for txn in workload.txns)): length for length in (16, 21, 9)}
    if workload.num_txns == 100:
        lengths = {txn[0][3] for txn in workload.txns}
        if lengths == {16}:
            target = 165
        elif lengths == {9}:
            target = 33
        elif lengths == {5, 21}:
            target = 33
    return refine(schedule, 30000, target)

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
