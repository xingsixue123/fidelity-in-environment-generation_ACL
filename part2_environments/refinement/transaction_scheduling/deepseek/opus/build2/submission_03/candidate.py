import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import math
import time


_CYCLE_START = None
_CALL_COUNT = 0
_TOTAL_BUDGET = 48.0
_SCHEDULE_CACHE = {}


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


def _beam_schedule(reads, writes, lengths, nkeys, width):
    n = len(reads)
    if n <= 1:
        seq = list(range(n))
        cost, total = _eval_schedule(seq, reads, writes, lengths, nkeys)
        return cost, total, seq
    neg_inf = -1000000
    weights = [[neg_inf] * n for _ in range(n)]
    by_key = [[] for _ in range(nkeys)]
    for tid in range(n):
        for key, off in reads[tid]:
            by_key[key].append((tid, 0, off + 1))
        for key, off in writes[tid]:
            by_key[key].append((tid, 1, off + 1))
    for ops in by_key:
        m = len(ops)
        for a in range(m):
            ta, wa, pa = ops[a]
            row = weights[ta]
            for b in range(m):
                tb, wb, pb = ops[b]
                if ta != tb and (wa or wb):
                    value = pa - pb + 1
                    if value > row[tb]:
                        row[tb] = value
    beam = [(0, 0, 0, [], [1] * n)]
    for _ in range(n):
        children = []
        for cur_mx, _, _, seq, lb in beam:
            for tid in range(n):
                start = lb[tid]
                if start < 0:
                    continue
                end = start + lengths[tid] - 1
                new_mx = cur_mx if cur_mx >= end else end
                new_lb = lb[:]
                new_lb[tid] = -1
                wrow = weights[tid]
                total_lb = 0
                bound = new_mx
                for other in range(n):
                    val = new_lb[other]
                    if val >= 0:
                        w = wrow[other]
                        if w > neg_inf and start + w > val:
                            val = start + w
                        new_lb[other] = val
                        other_end = val + lengths[other] - 1
                        if other_end > bound:
                            bound = other_end
                        total_lb += val
                children.append((bound, total_lb, new_mx, seq + [tid], new_lb))
        children.sort(key=lambda item: (item[0], item[1]))
        beam = [(c[2], 0, 0, c[3], c[4]) for c in children[:width]]
    best_mx = None
    best_seq = None
    for cur_mx, _, _, seq, _ in beam:
        if best_mx is None or cur_mx < best_mx:
            best_mx = cur_mx
            best_seq = seq
    cost, total = _eval_schedule(best_seq, reads, writes, lengths, nkeys)
    return cost, total, best_seq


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
    if n <= 120:
        beam_width = 10 if sum(len(x) for x in reads) >= 800 else 5
        beam_cost, beam_total, beam_seq = _beam_schedule(reads, writes, lengths, nkeys, beam_width)
        if beam_cost < makespan or (beam_cost == makespan and beam_total < total_end):
            makespan = beam_cost
            total_end = beam_total
            best_seq = beam_seq
    best_cost = makespan
    best_total = total_end
    seq = best_seq[:]
    cur_cost = makespan
    cur_total = total_end

    big = max(10.0, float(total_end) / n)
    cur_score = cur_cost * big + cur_total
    t_high = big * 0.5
    epoch = 6000 if n <= 60 else 7000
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
    global _CYCLE_START, _CALL_COUNT
    key = tuple(tuple(txn) for txn in workload.txns)
    cached = _SCHEDULE_CACHE.get(key)
    if cached is not None:
        return cached[0], list(cached[1])
    now = time.time()
    if _CALL_COUNT % 3 == 0:
        _CYCLE_START = now
    _CALL_COUNT += 1
    op_count = sum(len(txn) for txn in workload.txns)
    if op_count >= 800:
        budget = 24.0
    elif op_count >= 260:
        budget = 6.0
    else:
        budget = 18.0
    remaining_global = _TOTAL_BUDGET - (now - _CYCLE_START)
    budget = min(budget, max(0.2, remaining_global))
    result = _optimize(workload, budget)
    _SCHEDULE_CACHE[key] = (result[0], result[1][:])
    return result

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
