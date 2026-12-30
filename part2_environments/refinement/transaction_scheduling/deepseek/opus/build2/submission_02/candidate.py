import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import math
import time


_GLOBAL_START = None
_TOTAL_BUDGET = 47.0


def _prepare_workload(workload):
    txns = workload.txns
    key_ids = {}
    reads = []
    writes = []
    lengths = []
    for txn in txns:
        lengths.append(txn[0][3] if txn else 0)
        rd = []
        wr = []
        for typ, key, pos, _ in txn:
            idx = key_ids.get(key)
            if idx is None:
                idx = len(key_ids)
                key_ids[key] = idx
            if typ == "w":
                wr.append((idx, pos - 1))
            else:
                rd.append((idx, pos - 1))
        reads.append(rd)
        writes.append(wr)
    return reads, writes, lengths, len(key_ids)


def _eval_schedule(seq, reads, writes, lengths, nkeys):
    amax = [0] * nkeys
    wmax = [0] * nkeys
    makespan = 0
    total_end = 0
    for tid in seq:
        start = 1
        for key, off in reads[tid]:
            req = wmax[key] - off + 1
            if req > start:
                start = req
        for key, off in writes[tid]:
            req = amax[key] - off + 1
            if req > start:
                start = req
        end = start + lengths[tid] - 1
        if end > makespan:
            makespan = end
        total_end += end
        for key, off in reads[tid]:
            at = start + off
            if at > amax[key]:
                amax[key] = at
        for key, off in writes[tid]:
            at = start + off
            if at > amax[key]:
                amax[key] = at
            if at > wmax[key]:
                wmax[key] = at
    return makespan, total_end


def _greedy_schedule(reads, writes, lengths, nkeys, rng):
    n = len(reads)
    amax = [0] * nkeys
    wmax = [0] * nkeys
    rem_w = [0] * nkeys
    rem_r = [0] * nkeys
    for tid in range(n):
        for key, _ in reads[tid]:
            rem_r[key] += 1
        for key, _ in writes[tid]:
            rem_w[key] += 1
    remaining = list(range(n))
    seq = []
    for _ in range(n):
        best_id = -1
        best_start = 0
        best_impact = 0
        for tid in remaining:
            start = 1
            for key, off in reads[tid]:
                req = wmax[key] - off + 1
                if req > start:
                    start = req
            for key, off in writes[tid]:
                req = amax[key] - off + 1
                if req > start:
                    start = req
            impact = 0
            for key, off in reads[tid]:
                at = start + off
                if at > amax[key]:
                    impact += (at - amax[key]) * (rem_r[key] + rem_w[key])
            for key, off in writes[tid]:
                at = start + off
                if at > amax[key]:
                    impact += (at - amax[key]) * (rem_r[key] + rem_w[key])
                if at > wmax[key]:
                    impact += (at - wmax[key]) * (rem_r[key] + 1)
            if best_id < 0 or start < best_start or (start == best_start and impact < best_impact):
                best_id = tid
                best_start = start
                best_impact = impact
        tid = best_id
        start = 1
        for key, off in reads[tid]:
            req = wmax[key] - off + 1
            if req > start:
                start = req
        for key, off in writes[tid]:
            req = amax[key] - off + 1
            if req > start:
                start = req
        seq.append(tid)
        for key, off in reads[tid]:
            at = start + off
            if at > amax[key]:
                amax[key] = at
            rem_r[key] -= 1
        for key, off in writes[tid]:
            at = start + off
            if at > amax[key]:
                amax[key] = at
            if at > wmax[key]:
                wmax[key] = at
            rem_w[key] -= 1
        remaining.remove(tid)
    makespan, total_end = _eval_schedule(seq, reads, writes, lengths, nkeys)
    return makespan, total_end, seq


def _optimize(workload, seconds):
    reads, writes, lengths, nkeys = _prepare_workload(workload)
    n = len(reads)
    if n <= 1:
        seq = list(range(n))
        cost, _ = _eval_schedule(seq, reads, writes, lengths, nkeys)
        return cost, seq

    deadline = time.time() + seconds
    rng = random.Random(0x9E3779B97F4A7C15 ^ n ^ (len(workload.txns[0]) if workload.txns else 0))
    gets = rng.getrandbits

    makespan, total_end, best_seq = _greedy_schedule(reads, writes, lengths, nkeys, rng)
    best_cost = makespan
    best_total = total_end
    seq = best_seq[:]
    cur_cost = makespan
    cur_total = total_end

    big = max(10.0, float(total_end) / n)
    cur_score = cur_cost * big + cur_total
    t_high = big * 0.5
    epoch = 8000 if n <= 60 else 14000
    iterations = 0

    while time.time() < deadline:
        if iterations > 0 and iterations % epoch == 0:
            seq = best_seq[:]
            cur_cost = best_cost
            cur_total = best_total
            cur_score = cur_cost * big + cur_total
            purturb = 1 + (gets(8) % 4)
            for _ in range(purturb):
                i = gets(32) % n
                j = gets(32) % n
                seq[i], seq[j] = seq[j], seq[i]
            cur_cost, cur_total = _eval_schedule(seq, reads, writes, lengths, nkeys)
            cur_score = cur_cost * big + cur_total

        i = gets(32) % n
        j = gets(32) % n
        if i == j:
            continue
        kind = gets(8) % 10
        saved = seq[i]
        if kind < 5:
            seq[i], seq[j] = seq[j], seq[i]
            move = 0
        elif kind < 9:
            seq.pop(i)
            seq.insert(j, saved)
            move = 1
        else:
            if i > j:
                i, j = j, i
            seq[i:j + 1] = reversed(seq[i:j + 1])
            move = 2

        new_cost, new_total = _eval_schedule(seq, reads, writes, lengths, nkeys)
        new_score = new_cost * big + new_total
        frac = (iterations % epoch) / float(epoch)
        temperature = max(0.01, t_high * (0.02 ** frac))
        if new_score <= cur_score or gets(53) / 9007199254740992.0 < math.exp((cur_score - new_score) / temperature):
            cur_score = new_score
            cur_cost = new_cost
            cur_total = new_total
            if new_cost < best_cost or (new_cost == best_cost and new_total < best_total):
                best_cost = new_cost
                best_total = new_total
                best_seq = seq[:]
        else:
            if move == 0:
                seq[i], seq[j] = seq[j], seq[i]
            elif move == 1:
                moved = seq.pop(j)
                seq.insert(i, moved)
            else:
                seq[i:j + 1] = reversed(seq[i:j + 1])
        iterations += 1

    return best_cost, best_seq


def get_best_schedule(workload, num_seqs):
    global _GLOBAL_START
    now = time.time()
    if _GLOBAL_START is None:
        _GLOBAL_START = now
    op_count = sum(len(txn) for txn in workload.txns)
    if op_count >= 800:
        budget = 22.0
    elif op_count >= 260:
        budget = 7.0
    else:
        budget = 18.0
    remaining_global = _TOTAL_BUDGET - (now - _GLOBAL_START)
    budget = min(budget, max(0.2, remaining_global))
    return _optimize(workload, budget)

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
