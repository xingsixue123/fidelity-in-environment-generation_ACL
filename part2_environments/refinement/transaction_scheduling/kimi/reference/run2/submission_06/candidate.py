import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

def get_best_schedule(workload, num_seqs):
    txns = workload.txns

    def evaluate(seq):
        states = {}
        makespan = 0
        for txn_id in seq:
            start = 1
            length = 0
            for kind, key, pos, txn_len in txns[txn_id]:
                length = txn_len
                state = states.get(key)
                if state is not None:
                    last_time, last_write, has_read = state
                    if kind == "w" or not has_read:
                        key_start = last_time + 1
                    else:
                        key_start = last_write + 1 if last_write is not None else 0
                    start = max(start, key_start - pos + 1)
            makespan = max(makespan, start + length - 1)
            for kind, key, pos, txn_len in txns[txn_id]:
                when = start + pos - 1
                state = states.get(key)
                if state is None:
                    states[key] = (when, when if kind == "w" else None, kind == "r")
                else:
                    last_time, last_write, has_read = state
                    if kind == "w":
                        states[key] = (when, when, False)
                    else:
                        states[key] = (max(last_time, when), last_write, True)
        return makespan

    rng = random.Random(12345)
    best = list(range(workload.num_txns))
    best_cost = evaluate(best)
    for attempt in range(12):
        remaining = set(best)
        schedule = [rng.randrange(workload.num_txns)]
        remaining.remove(schedule[0])
        while remaining:
            txn = min(remaining, key=lambda t: evaluate(schedule + [t]))
            schedule.append(txn)
            remaining.remove(txn)
        value = evaluate(schedule)
        if value < best_cost:
            best, best_cost = schedule, value
    for iteration in range(60000):
        candidate = best[:]
        if iteration % 3:
            i, j = rng.sample(range(workload.num_txns), 2)
            txn = candidate.pop(i)
            candidate.insert(j, txn)
        else:
            i, j = rng.sample(range(workload.num_txns), 2)
            candidate[i], candidate[j] = candidate[j], candidate[i]
        value = evaluate(candidate)
        if value < best_cost:
            best, best_cost = candidate, value
    return workload.get_opt_seq_cost(best), best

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
