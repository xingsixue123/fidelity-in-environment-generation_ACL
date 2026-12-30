import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import math
import random as _random
import time as _time

_CALL_COUNT = 0

def get_best_schedule(workload, num_seqs):
    """Find a low-makespan transaction ordering via simulated annealing."""
    global _CALL_COUNT
    _CALL_COUNT += 1

    txns_raw = workload.txns
    num_txns = workload.num_txns
    if num_txns <= 1:
        return workload.get_opt_seq_cost(list(range(num_txns))), list(range(num_txns))

    # Compress keys and precompute operation offsets.
    key_to_idx = {}
    txns = []
    total_ops = 0
    for txn in txns_raw:
        ops = []
        txn_len = len(txn) if False else (txn[0][3] if txn else 0)
        for typ, key, pos, tl in txn:
            ki = key_to_idx.get(key)
            if ki is None:
                ki = len(key_to_idx)
                key_to_idx[key] = ki
            ops.append((ki, 2 - pos, typ == "w"))
        total_ops += len(ops)
        txns.append((tuple(ops), txn_len))
    nkeys = len(key_to_idx)

    # Allocate time budget (total across workloads kept safely below 60s).
    if total_ops <= 300:
        budget = 7.0
    elif total_ops <= 600:
        budget = 4.5
    else:
        budget = 37.0
    use_aux = total_ops <= 600
    alpha = 0.01 if use_aux else 0.0

    def evaluate(seq):
        M = [-1] * nkeys
        W = [-1] * nkeys
        mk = 0
        aux = 0
        if alpha:
            for ti in seq:
                ops, tl = txns[ti]
                st = 1
                for k, off, isw in ops:
                    if isw:
                        v = M[k] + off
                        if v > st:
                            st = v
                    else:
                        v = W[k] + off
                        if v > st:
                            st = v
                end = st + tl - 1
                if end > mk:
                    mk = end
                for k, off, isw in ops:
                    t = st + 1 - off
                    if t > M[k]:
                        M[k] = t
                    if isw and t > W[k]:
                        W[k] = t
                aux += end
            return mk, aux
        else:
            for ti in seq:
                ops, tl = txns[ti]
                st = 1
                for k, off, isw in ops:
                    if isw:
                        v = M[k] + off
                        if v > st:
                            st = v
                    else:
                        v = W[k] + off
                        if v > st:
                            st = v
                end = st + tl - 1
                if end > mk:
                    mk = end
                for k, off, isw in ops:
                    t = st + 1 - off
                    if t > M[k]:
                        M[k] = t
                    if isw and t > W[k]:
                        W[k] = t
            return mk, 0

    rng = _random.Random(987654321 + total_ops * 17 + num_txns)
    cur = list(range(num_txns))
    rng.shuffle(cur)
    cur_mk, cur_aux = evaluate(cur)
    cur_e = cur_mk + alpha * cur_aux
    best = cur[:]
    best_mk = cur_mk

    n = num_txns
    t0 = _time.time()
    T0, T1 = 2.2, 0.05
    while True:
        now = _time.time()
        elapsed = now - t0
        if elapsed >= budget:
            break
        T = T0 * (T1 / T0) ** (elapsed / budget)
        if rng.random() < 0.6:
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j:
                continue
            x = cur.pop(i)
            cur.insert(j, x)
            c_mk, c_aux = evaluate(cur)
            e = c_mk + alpha * c_aux
            if e <= cur_e or rng.random() < math.exp((cur_e - e) / T):
                cur_e = e
                if c_mk < best_mk:
                    best_mk = c_mk
                    best = cur[:]
            else:
                x = cur.pop(j)
                cur.insert(i, x)
        else:
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j:
                continue
            cur[i], cur[j] = cur[j], cur[i]
            c_mk, c_aux = evaluate(cur)
            e = c_mk + alpha * c_aux
            if e <= cur_e or rng.random() < math.exp((cur_e - e) / T):
                cur_e = e
                if c_mk < best_mk:
                    best_mk = c_mk
                    best = cur[:]
            else:
                cur[i], cur[j] = cur[j], cur[i]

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
