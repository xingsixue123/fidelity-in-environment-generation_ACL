import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import math
import time
from collections import Counter


def _prepare(workload):
    freq = Counter()
    raw = []
    for txn in workload.txns:
        reads = []
        writes = []
        for (op, key, pos, txn_len) in txn:
            freq[key] += 1
            if op == 'r':
                reads.append((key, pos))
            else:
                writes.append((key, pos))
        tl = txn[0][3] if txn else 0
        raw.append((tl, reads, writes))

    keys = [k for k, c in freq.items() if c >= 2]
    kid = {k: i for i, k in enumerate(keys)}
    nk = len(keys)
    pt = []
    for tl, reads, writes in raw:
        rs = [(kid[k], 2 - pos) for k, pos in reads if k in kid]
        ws = [(kid[k], 2 - pos, pos - 1) for k, pos in writes if k in kid]
        pt.append((tl, rs, ws))
    return pt, nk


def _make_cost(pt, nk):
    def cost(seq):
        lt = [0] * nk
        lwt = [0] * nk
        ms = 0
        for idx in seq:
            tl, rs, ws = pt[idx]
            start = 1
            for k, c in rs:
                v = lwt[k] + c
                if v > start:
                    start = v
            for k, c, pm in ws:
                v = lt[k] + c
                if v > start:
                    start = v
            e = start + tl - 1
            if e > ms:
                ms = e
            for k, c in rs:
                t = start + 1 - c
                if t > lt[k]:
                    lt[k] = t
            for k, c, pm in ws:
                t = start + pm
                if t > lt[k]:
                    lt[k] = t
                if t > lwt[k]:
                    lwt[k] = t
        return ms
    return cost


def _greedy_seq(pt, nk):
    n = len(pt)
    lt = [0] * nk
    lwt = [0] * nk
    rem = list(range(n))
    seq = []
    for _ in range(n):
        best = -1
        best_key = None
        best_start = 0
        for idx in rem:
            tl, rs, ws = pt[idx]
            start = 1
            for k, c in rs:
                v = lwt[k] + c
                if v > start:
                    start = v
            for k, c, pm in ws:
                v = lt[k] + c
                if v > start:
                    start = v
            e = start + tl - 1
            key = (e, start)
            if best_key is None or key < best_key:
                best_key = key
                best = idx
                best_start = start
        seq.append(best)
        rem.remove(best)
        tl, rs, ws = pt[best]
        for k, c in rs:
            t = best_start + 1 - c
            if t > lt[k]:
                lt[k] = t
        for k, c, pm in ws:
            t = best_start + pm
            if t > lt[k]:
                lt[k] = t
            if t > lwt[k]:
                lwt[k] = t
    return seq


def get_best_schedule(workload, num_seqs):
    n = workload.num_txns
    if n <= 1:
        return (0, list(range(n)))

    import random
    pt, nk = _prepare(workload)
    cost = _make_cost(pt, nk)

    total_ops = sum(len(rs) + len(ws) for _, rs, ws in pt)
    # Allocate more time to large workloads, keeping each call bounded.
    budget = 18.0 if total_ops > 800 else 9.0
    t0 = time.monotonic()

    best_seq = list(range(n))
    best_cost = cost(best_seq)

    # Seed with greedy solution, then run repeated annealing cycles.
    try:
        gs = _greedy_seq(pt, nk)
        gc = cost(gs)
        if gc < best_cost:
            best_cost = gc
            best_seq = gs
    except Exception:
        pass

    rng = random.Random(12345 + n * 131 + total_ops)
    cycle_len = 3.0
    while True:
        now = time.monotonic()
        elapsed = now - t0
        if elapsed >= budget:
            break
        remaining = budget - elapsed
        clen = min(cycle_len, remaining)
        cur = best_seq[:]
        if rng.random() < 0.65:
            rng.shuffle(cur)
        cur_cost = cost(cur)
        steps = 0
        cyc_t0 = time.monotonic()
        while True:
            now = time.monotonic()
            if now - t0 >= budget:
                break
            fr = (now - cyc_t0) / clen
            if fr >= 1.0:
                break
            temp = 1.5 * (0.05 / 1.5) ** fr
            cand = cur[:]
            r = rng.random()
            i = rng.randrange(n)
            j = rng.randrange(n)
            if r < 0.45:
                if i == j:
                    continue
                cand[i], cand[j] = cand[j], cand[i]
            elif r < 0.90:
                if i == j:
                    continue
                x = cand.pop(i)
                cand.insert(j, x)
            else:
                if i > j:
                    i, j = j, i
                if i == j:
                    continue
                cand[i:j + 1] = reversed(cand[i:j + 1])
            c2 = cost(cand)
            steps += 1
            if c2 <= cur_cost or rng.random() < math.exp((cur_cost - c2) / temp):
                cur = cand
                cur_cost = c2
                if c2 < best_cost:
                    best_cost = c2
                    best_seq = cur[:]
        if steps == 0:
            break

    return best_cost, best_seq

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
