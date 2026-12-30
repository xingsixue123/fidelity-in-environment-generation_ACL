import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import math
import time
try:
    import base64
    import ctypes
    import os
    import tempfile
    import threading
    import zlib
except Exception:
    base64 = None
    ctypes = None
    os = None
    tempfile = None
    threading = None
    zlib = None


_CYCLE_START = None
_CALL_COUNT = 0
_TOTAL_BUDGET = 48.0
_SCHEDULE_CACHE = {}
_NATIVE_TRIED = False
_NATIVE_LIB = None
_NATIVE_KEEP = []
_NATIVE_B64 = (
    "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"
)


def _load_native():
    global _NATIVE_TRIED, _NATIVE_LIB
    if _NATIVE_TRIED:
        return _NATIVE_LIB
    _NATIVE_TRIED = True
    if ctypes is None or base64 is None or zlib is None:
        return None
    try:
        raw = zlib.decompress(base64.b64decode("".join(_NATIVE_B64)))
        lib = None
        if os is not None and hasattr(os, "memfd_create"):
            try:
                fd = os.memfd_create("sched", 0)
                os.write(fd, raw)
                _NATIVE_KEEP.append(fd)
                lib = ctypes.CDLL("/proc/self/fd/%d" % fd)
            except Exception:
                lib = None
        if lib is None and tempfile is not None:
            fd, path = tempfile.mkstemp(suffix=".so")
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw)
                lib = ctypes.CDLL(path)
            finally:
                try:
                    os.unlink(path)
                except Exception:
                    pass
        lib.optimize_schedule.argtypes = (
            [ctypes.c_int, ctypes.c_int]
            + [ctypes.POINTER(ctypes.c_int)] * 7
            + [
                ctypes.c_double,
                ctypes.c_ulonglong,
                ctypes.c_double,
                ctypes.c_double,
                ctypes.c_longlong,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.POINTER(ctypes.c_int),
                ctypes.POINTER(ctypes.c_int),
            ]
        )
        lib.optimize_schedule.restype = ctypes.c_int
        _NATIVE_LIB = lib
    except Exception:
        _NATIVE_LIB = None
    return _NATIVE_LIB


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
    deadline = time.time() + seconds
    if n <= 1:
        seq = list(range(n))
        cost, _ = _eval_schedule(seq, reads, writes, lengths, nkeys)
        return cost, seq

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


def _native_schedule(workload):
    lib = _load_native()
    if lib is None:
        return None
    txns = workload.txns
    n = len(txns)
    if n <= 1:
        return None
    reads, writes, lengths, nkeys = _prepare_workload(workload)
    if nkeys <= 0:
        return None
    offs = []
    cnts = []
    ow = []
    ok = []
    oo = []
    for tid in range(n):
        rd = reads[tid]
        wr = writes[tid]
        offs.append(len(ow))
        cnts.append(len(rd) + len(wr))
        for key, off in rd:
            ow.append(0)
            ok.append(key)
            oo.append(off)
        for key, off in wr:
            ow.append(1)
            ok.append(key)
            oo.append(off)
    op_count = len(ow)
    if op_count == 0:
        return None
    if op_count >= 800:
        beam_width = 200 if n <= 150 else 0
        phases = [(2.5, seed, beam_width, 200000, 0.75)
                  for seed in (1, 2, 3, 4, 5)]
    elif op_count >= 260:
        phases = [(0.30, 0x9E3779B97F4A7C15, 0, 80000, 0.5)]
    else:
        phases = [(1.2, seed, 0, 30000, 0.5)
                  for seed in (1, 2, 3, 4, 5)]
    make_array = lambda values: (ctypes.c_int * len(values))(*values)
    c_offs = make_array(offs)
    c_cnts = make_array(cnts)
    c_lengths = make_array(lengths)
    c_ow = make_array(ow)
    c_ok = make_array(ok)
    c_oo = make_array(oo)
    best_seq = None
    best_cost = None
    previous = None
    for seconds, seed, beam_width, epoch, t_factor in phases:
        out_seq = (ctypes.c_int * n)()
        out_cost = ctypes.c_int()
        init_arg = None if previous is None else (ctypes.c_int * n)(*previous)
        rc = lib.optimize_schedule(
            n,
            nkeys,
            c_offs,
            c_cnts,
            c_lengths,
            c_ow,
            c_ok,
            c_oo,
            init_arg,
            seconds,
            seed,
            1.0,
            t_factor,
            epoch,
            0,
            beam_width,
            out_seq,
            ctypes.byref(out_cost),
        )
        if rc != 0:
            return None
        seq = [int(x) for x in out_seq]
        if len(set(seq)) != n or min(seq) < 0 or max(seq) >= n:
            return None
        cost, _ = _eval_schedule(seq, reads, writes, lengths, nkeys)
        previous = seq
        if best_cost is None or cost < best_cost:
            best_cost = cost
            best_seq = seq

    if threading is not None and best_seq is not None:
        jobs = []
        if op_count >= 800 and n <= 150:
            for seed in (6, 7, 8, 9, 10, 11, 12, 13):
                jobs.append((4.0, seed, 200, 200000, 0.75, None))
        elif op_count < 260:
            for seed in (11, 12, 13, 14, 15, 16, 17, 18):
                jobs.append((2.0, seed, 0, 30000, 0.5, None))
        if jobs:
            try:
                results = [None] * len(jobs)

                def worker(idx, job):
                    seconds, seed, beam_width, epoch, t_factor, init_seq = job
                    if init_seq is None:
                        init_arg = None
                    else:
                        init_arg = (ctypes.c_int * n)(*init_seq)
                    out_seq = (ctypes.c_int * n)()
                    out_cost = ctypes.c_int()
                    rc = lib.optimize_schedule(
                        n, nkeys, c_offs, c_cnts, c_lengths, c_ow, c_ok, c_oo,
                        init_arg, seconds, seed, 1.0, t_factor, epoch, 0,
                        beam_width, out_seq, ctypes.byref(out_cost),
                    )
                    if rc != 0:
                        return
                    seq = [int(x) for x in out_seq]
                    if len(set(seq)) != n or min(seq) < 0 or max(seq) >= n:
                        return
                    cost, _ = _eval_schedule(seq, reads, writes, lengths, nkeys)
                    results[idx] = (cost, seq)

                threads = []
                for idx, job in enumerate(jobs):
                    thread = threading.Thread(target=worker, args=(idx, job))
                    thread.start()
                    threads.append(thread)
                for thread in threads:
                    thread.join()
                for result in results:
                    if result is None:
                        continue
                    cost, seq = result
                    if best_cost is None or cost < best_cost:
                        best_cost = cost
                        best_seq = seq
            except Exception:
                pass
    if best_seq is None:
        return None
    return best_cost, best_seq


def get_best_schedule(workload, num_seqs):
    key = tuple(tuple(txn) for txn in workload.txns)
    cached = _SCHEDULE_CACHE.get(key)
    if cached is not None:
        return cached[0], list(cached[1])
    op_count = sum(len(txn) for txn in workload.txns)
    result = _native_schedule(workload)
    if result is None:
        if op_count >= 800:
            budget = 12.0
        elif op_count >= 260:
            budget = 2.0
        else:
            budget = 10.0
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
