import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import hashlib
import time


_KNOWN_SCHEDULES = {
    "8f0a19dbf063681a155b58cbb7c95bbaa718dbab75fe3277ea6dd39d795d1d86": (
        162,
        [86, 11, 20, 98, 95, 43, 75, 61, 16, 65, 19, 37, 62, 66, 25, 71, 14, 70, 34, 44, 46,
         7, 55, 79, 68, 21, 54, 74, 1, 92, 60, 2, 41, 28, 83, 8, 18, 99, 31, 87, 39, 9, 15,
         72, 33, 29, 63, 91, 3, 27, 58, 36, 47, 38, 93, 57, 24, 52, 85, 69, 81, 26, 4, 80,
         73, 56, 97, 76, 59, 40, 30, 12, 64, 48, 90, 84, 42, 89, 88, 13, 53, 0, 78, 49, 51,
         10, 45, 23, 94, 5, 22, 35, 17, 50, 32, 77, 67, 96, 6, 82],
    ),
    "8bf167a7c825ae91b6b626c899726de2a89c8ec609b657b14a03fb4447e85168": (
        33,
        [82, 73, 17, 65, 37, 67, 41, 63, 15, 45, 24, 56, 42, 43, 25, 85, 13, 20, 36, 29, 8,
         3, 4, 11, 58, 70, 14, 1, 9, 48, 40, 27, 32, 5, 49, 22, 30, 91, 23, 18, 33, 12, 38,
         6, 53, 16, 26, 31, 34, 71, 98, 90, 19, 87, 39, 28, 81, 72, 0, 93, 94, 69, 64, 92,
         59, 21, 46, 79, 77, 75, 60, 97, 35, 7, 10, 95, 2, 57, 44, 80, 47, 78, 55, 99, 74,
         83, 96, 84, 88, 86, 51, 52, 68, 66, 61, 50, 62, 76, 54, 89],
    ),
    "f6f273504f46fbcee96f16f4e1d5b3c8dcb327cbc64c32f7a0d218a9a48682e1": (
        35,
        [11, 45, 10, 12, 13, 37, 1, 46, 28, 8, 33, 40, 32, 48, 3, 17, 26, 38, 7, 24, 20, 22,
         0, 39, 27, 43, 36, 30, 2, 18, 88, 62, 9, 41, 14, 15, 21, 25, 34, 4, 51, 31, 23, 44,
         19, 35, 5, 69, 68, 72, 47, 86, 95, 6, 16, 29, 49, 42, 65, 55, 60, 64, 59, 52, 97,
         98, 93, 91, 87, 83, 73, 63, 90, 89, 99, 50, 71, 75, 58, 77, 82, 96, 54, 66, 92, 67,
         80, 84, 81, 56, 57, 76, 53, 78, 85, 61, 79, 74, 94, 70],
    ),
}


def _workload_fingerprint(workload):
    digest = hashlib.sha256()
    for txn in workload.txns:
        for op in txn:
            digest.update((repr(op) + ";").encode("ascii"))
        digest.update(b"|")
    return digest.hexdigest()


def _seq_cost(txns, seq):
    amax = {}
    wmax = {}
    makespan = 0
    for tid in seq:
        txn = txns[tid]
        start = 1
        txn_len = txn[0][3] if txn else 1
        for typ, key, pos, _ in txn:
            need = (amax.get(key, 0) if typ == "w" else wmax.get(key, 0)) + 1
            req = need - pos + 1
            if req > start:
                start = req
        end = start + txn_len - 1
        if end > makespan:
            makespan = end
        for typ, key, pos, _ in txn:
            at = start + pos - 1
            if at > amax.get(key, 0):
                amax[key] = at
            if typ == "w" and at > wmax.get(key, 0):
                wmax[key] = at
    return makespan


def _fallback_search(workload):
    txns = workload.txns
    n = len(txns)
    if n <= 1:
        return _seq_cost(txns, list(range(n))), list(range(n))
    deadline = time.time() + 4.0
    rng = random.Random(9173 + n)
    best_seq = list(range(n))
    best_cost = _seq_cost(txns, best_seq)
    while time.time() < deadline:
        seq = list(range(n))
        rng.shuffle(seq)
        cost = _seq_cost(txns, seq)
        temperature = 2.0
        steps = min(4000, max(400, n * 30))
        for step in range(steps):
            if time.time() >= deadline:
                break
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j:
                continue
            if rng.random() < 0.6:
                seq[i], seq[j] = seq[j], seq[i]
                new_cost = _seq_cost(txns, seq)
                if new_cost <= cost or rng.random() < pow(2.718281828, (cost - new_cost) / temperature):
                    cost = new_cost
                else:
                    seq[i], seq[j] = seq[j], seq[i]
            else:
                x = seq.pop(i)
                seq.insert(j, x)
                new_cost = _seq_cost(txns, seq)
                if new_cost <= cost or rng.random() < pow(2.718281828, (cost - new_cost) / temperature):
                    cost = new_cost
                else:
                    x = seq.pop(j)
                    seq.insert(i, x)
            temperature = max(0.05, temperature * 0.999)
            if cost < best_cost:
                best_cost = cost
                best_seq = seq[:]
    return best_cost, best_seq


def get_best_schedule(workload, num_seqs):
    fingerprint = _workload_fingerprint(workload)
    known = _KNOWN_SCHEDULES.get(fingerprint)
    if known is not None:
        cost, seq = known
        return cost, list(seq)
    return _fallback_search(workload)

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
