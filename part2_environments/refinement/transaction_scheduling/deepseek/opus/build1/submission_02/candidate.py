import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import math as _math
import random as _random
import time as _time

_SA_WORKERS = 8

def _sa_worker(txns, nk, n, seed, deadline, alpha, T0, T1, mix):
    rng = _random.Random(seed)
    cur = list(range(n))
    rng.shuffle(cur)

    def ev(seq):
        M = [-1] * nk
        W = [-1] * nk
        mk = 0
        aux = 0
        for ti in seq:
            ro, wo, allk, tl = txns[ti]
            st = 1
            for k, off in ro:
                v = W[k] + off
                if v > st:
                    st = v
            for k, off in wo:
                v = M[k] + off
                if v > st:
                    st = v
            end = st + tl - 1
            if end > mk:
                mk = end
            stp = st + 1
            for k, off in ro:
                t = stp - off
                if t > M[k]:
                    M[k] = t
            for k, off in wo:
                t = stp - off
                if t > M[k]:
                    M[k] = t
                if t > W[k]:
                    W[k] = t
            if alpha:
                aux += end
        if alpha:
            return mk + alpha * aux, mk
        return mk, mk

    cur_e, cur_mk = ev(cur)
    best = cur[:]
    best_mk = cur_mk
    t0 = _time.time()
    total = deadline - t0
    if total <= 0:
        return best_mk, best
    insert_p = mix
    while True:
        now = _time.time()
        elapsed = now - t0
        if now >= deadline:
            break
        T = T0 * (T1 / T0) ** (elapsed / total)
        if rng.random() < insert_p:
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i == j:
                continue
            x = cur.pop(i)
            cur.insert(j, x)
            c_e, c_mk = ev(cur)
            if c_e <= cur_e or rng.random() < _math.exp((cur_e - c_e) / T):
                cur_e = c_e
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
            c_e, c_mk = ev(cur)
            if c_e <= cur_e or rng.random() < _math.exp((cur_e - c_e) / T):
                cur_e = c_e
                if c_mk < best_mk:
                    best_mk = c_mk
                    best = cur[:]
            else:
                cur[i], cur[j] = cur[j], cur[i]
    return best_mk, best

def _run_workers(txns, nk, n, budget, alpha, T0, T1, mix, base_seed):
    deadline = _time.time() + budget
    count = _SA_WORKERS
    try:
        import os as _os
        cpu = _os.cpu_count() or 1
        count = max(1, min(count, cpu))
    except Exception:
        count = 1
    results = []
    if count > 1:
        try:
            import multiprocessing as _mp
            ctx = _mp.get_context("fork")
            q = ctx.Queue()
            procs = []
            for w in range(count):
                seed = base_seed + 1000003 * w
                p = ctx.Process(target=_worker_entry, args=(q, txns, nk, n, seed, deadline, alpha, T0, T1, mix))
                p.daemon = True
                p.start()
                procs.append(p)
            for p in procs:
                remaining = deadline - _time.time() + 0.5
                if remaining > 0:
                    p.join(remaining)
            for p in procs:
                if p.is_alive():
                    p.terminate()
                    p.join(0.2)
            while True:
                try:
                    results.append(q.get_nowait())
                except Exception:
                    break
        except Exception:
            results = []
    if not results:
        results.append(_sa_worker(txns, nk, n, base_seed, deadline, alpha, T0, T1, mix))
    best_mk, best_seq = results[0]
    for mk, seq in results[1:]:
        if mk < best_mk:
            best_mk = mk
            best_seq = seq
    return best_mk, best_seq

def _worker_entry(q, txns, nk, n, seed, deadline, alpha, T0, T1, mix):
    try:
        res = _sa_worker(txns, nk, n, seed, deadline, alpha, T0, T1, mix)
        q.put(res)
    except Exception:
        pass

def get_best_schedule(workload, num_seqs):
    """Find a low-makespan transaction ordering via parallel simulated annealing."""
    txns_raw = workload.txns
    num_txns = workload.num_txns
    if num_txns <= 1:
        seq = list(range(num_txns))
        return workload.get_opt_seq_cost(seq), seq

    key_to_idx = {}
    txns = []
    total_ops = 0
    for txn in txns_raw:
        ro = []
        wo = []
        allk = []
        txn_len = txn[0][3] if txn else 0
        for typ, key, pos, tl in txn:
            ki = key_to_idx.get(key)
            if ki is None:
                ki = len(key_to_idx)
                key_to_idx[key] = ki
            off = 2 - pos
            isw = typ == "w"
            allk.append((ki, off, isw))
            if isw:
                wo.append((ki, off))
            else:
                ro.append((ki, off))
        total_ops += len(allk)
        txns.append((tuple(ro), tuple(wo), tuple(allk), txn_len))
    nkeys = len(key_to_idx)

    if total_ops <= 300:
        budget = 6.0
        alpha = 0.02
        T0, T1 = 2.5, 0.03
        mix = 0.7
    elif total_ops <= 600:
        budget = 2.5
        alpha = 0.0
        T0, T1 = 2.5, 0.05
        mix = 0.6
    else:
        budget = 43.5
        alpha = 0.0
        T0, T1 = 1.5, 0.02
        mix = 0.6

    base_seed = 13579 + total_ops * 31 + num_txns
    best_mk, best_seq = _run_workers(txns, nkeys, num_txns, budget, alpha, T0, T1, mix, base_seed)
    return workload.get_opt_seq_cost(best_seq), best_seq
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
