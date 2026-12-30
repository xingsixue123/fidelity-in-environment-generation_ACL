import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import ctypes as _ctypes
import math as _math
import os as _os
import random as _random
import subprocess as _subprocess
import tempfile as _tempfile
import time as _time

_C_SOURCE = r"""
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <time.h>

static inline uint64_t xs64(uint64_t *s) {
    uint64_t x = *s;
    x ^= x << 13; x ^= x >> 7; x ^= x << 17;
    *s = x;
    return x;
}
static double now_sec(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}

static int eval_seq(int n, int nk, const int *op_start, const int *op_key,
                    const int *op_off, const int *op_isw, const int *txn_len,
                    const int *seq, double alpha, int *M, int *W, int *out_mk) {
    for (int k = 0; k < nk; k++) { M[k] = -1; W[k] = -1; }
    int mk = 0;
    double aux = 0.0;
    for (int j = 0; j < n; j++) {
        int ti = seq[j];
        int a = op_start[ti], b = op_start[ti + 1];
        int st = 1;
        for (int p = a; p < b; p++) {
            int k = op_key[p];
            int v = (op_isw[p] ? M[k] : W[k]) + op_off[p];
            if (v > st) st = v;
        }
        int end = st + txn_len[ti] - 1;
        if (end > mk) mk = end;
        int stp = st + 1;
        for (int p = a; p < b; p++) {
            int k = op_key[p];
            int t = stp - op_off[p];
            if (t > M[k]) M[k] = t;
            if (op_isw[p] && t > W[k]) W[k] = t;
        }
        if (alpha != 0.0) aux += (double)end;
    }
    *out_mk = mk;
    if (alpha != 0.0) return (int)(mk + alpha * aux);
    return mk;
}

int eval_one(int n, int nk, const int *op_start, const int *op_key,
             const int *op_off, const int *op_isw, const int *txn_len,
             const int *seq, double alpha) {
    int *M = (int *)malloc(sizeof(int) * nk);
    int *W = (int *)malloc(sizeof(int) * nk);
    int mk;
    int e = eval_seq(n, nk, op_start, op_key, op_off, op_isw, txn_len, seq, alpha, M, W, &mk);
    free(M); free(W);
    return e;
}

int optimize(int n, int nk,
             const int *op_start, const int *op_key, const int *op_off,
             const int *op_isw, const int *txn_len,
             uint64_t seed, double budget, double T0, double T1,
             double alpha, double mix, int *out_seq, long long *out_iters) {
    int *cur = (int *)malloc(sizeof(int) * n);
    int *best = (int *)malloc(sizeof(int) * n);
    int *M = (int *)malloc(sizeof(int) * nk);
    int *W = (int *)malloc(sizeof(int) * nk);
    int best_mk = 1000000000;
    for (int i = 0; i < n; i++) cur[i] = i;
    uint64_t rs = seed ? seed : 88172645463325252ULL;
    for (int i = n - 1; i > 0; i--) {
        int j = (int)(xs64(&rs) % (uint64_t)(i + 1));
        int t = cur[i]; cur[i] = cur[j]; cur[j] = t;
    }
    int mk;
    double cur_e = (double)eval_seq(n, nk, op_start, op_key, op_off, op_isw, txn_len, cur, alpha, M, W, &mk);
    memcpy(best, cur, sizeof(int) * n);
    best_mk = mk;
    double t0 = now_sec();
    long long it = 0;
    double T_cur = T0;
    while (1) {
        if ((it & 2047) == 0) {
            double el = now_sec() - t0;
            if (el >= budget) break;
            T_cur = T0 * pow(T1 / T0, el / budget);
            if (T_cur < 1e-9) T_cur = 1e-9;
        }
        it++;
        double T = T_cur;
        int i = (int)(xs64(&rs) % (uint64_t)n);
        int j = (int)(xs64(&rs) % (uint64_t)n);
        if (i == j) continue;
        double u = (double)(xs64(&rs) >> 11) * (1.0 / 9007199254740992.0);
        int moved = 0;
        if (u < mix) {
            if (i < j) {
                int x = cur[i];
                memmove(&cur[i], &cur[i+1], sizeof(int) * (j - i));
                cur[j] = x;
            } else {
                int x = cur[i];
                memmove(&cur[j+1], &cur[j], sizeof(int) * (i - j));
                cur[j] = x;
            }
            moved = 1;
        } else {
            int t = cur[i]; cur[i] = cur[j]; cur[j] = t;
            moved = 2;
        }
        int nmk;
        double ne = (double)eval_seq(n, nk, op_start, op_key, op_off, op_isw, txn_len, cur, alpha, M, W, &nmk);
        int accept = 0;
        if (ne <= cur_e) accept = 1;
        else {
            double r = (double)(xs64(&rs) >> 11) * (1.0 / 9007199254740992.0);
            if (r < exp((cur_e - ne) / T)) accept = 1;
        }
        if (accept) {
            cur_e = ne;
            if (nmk < best_mk) {
                best_mk = nmk;
                memcpy(best, cur, sizeof(int) * n);
            }
        } else {
            if (moved == 1) {
                if (i < j) {
                    int x = cur[j];
                    memmove(&cur[i+1], &cur[i], sizeof(int) * (j - i));
                    cur[i] = x;
                } else {
                    int x = cur[j];
                    memmove(&cur[j], &cur[j+1], sizeof(int) * (i - j));
                    cur[i] = x;
                }
            } else {
                int t = cur[i]; cur[i] = cur[j]; cur[j] = t;
            }
        }
    }
    if (out_iters) *out_iters = it;
    memcpy(out_seq, best, sizeof(int) * n);
    free(cur); free(best); free(M); free(W);
    return best_mk;
}
"""

_C_LIB = None
_C_LIB_TRIED = False
_C_LIB_LOCK = None

def _get_c_lib():
    global _C_LIB, _C_LIB_TRIED
    if _C_LIB_TRIED:
        return _C_LIB
    _C_LIB_TRIED = True
    try:
        tmpdir = _tempfile.mkdtemp(prefix="txnsa_")
    except Exception:
        return None
    cpath = _os.path.join(tmpdir, "sa.c")
    spath = _os.path.join(tmpdir, "sa.so")
    try:
        with open(cpath, "w") as f:
            f.write(_C_SOURCE)
    except Exception:
        return None
    compiled = False
    for compiler in ("gcc", "cc", "clang"):
        try:
            res = _subprocess.run(
                [compiler, "-O3", "-shared", "-fPIC", "-o", spath, cpath, "-lm"],
                stdout=_subprocess.DEVNULL, stderr=_subprocess.DEVNULL, timeout=20)
            if res.returncode == 0 and _os.path.exists(spath):
                compiled = True
                break
        except Exception:
            continue
    if not compiled:
        return None
    try:
        lib = _ctypes.CDLL(spath)
        ip = _ctypes.POINTER(_ctypes.c_int)
        lib.eval_one.restype = _ctypes.c_int
        lib.eval_one.argtypes = [_ctypes.c_int, _ctypes.c_int, ip, ip, ip, ip, ip, ip, _ctypes.c_double]
        lib.optimize.restype = _ctypes.c_int
        lib.optimize.argtypes = [
            _ctypes.c_int, _ctypes.c_int, ip, ip, ip, ip, ip,
            _ctypes.c_uint64, _ctypes.c_double, _ctypes.c_double,
            _ctypes.c_double, _ctypes.c_double, _ctypes.c_double,
            ip, _ctypes.POINTER(_ctypes.c_longlong)]
        _C_LIB = lib
        return lib
    except Exception:
        return None

def _build_problem(workload):
    key_to_idx = {}
    starts = [0]
    keys = []
    offs = []
    isw = []
    lens = []
    py_txns = []
    for txn in workload.txns:
        txn_len = txn[0][3] if txn else 0
        ro = []
        wo = []
        for typ, key, pos, tl in txn:
            ki = key_to_idx.get(key)
            if ki is None:
                ki = len(key_to_idx)
                key_to_idx[key] = ki
            keys.append(ki)
            offs.append(2 - pos)
            is_w = (typ == "w")
            isw.append(1 if is_w else 0)
            if is_w:
                wo.append((ki, 2 - pos))
            else:
                ro.append((ki, 2 - pos))
        starts.append(len(keys))
        lens.append(txn_len)
        py_txns.append((tuple(ro), tuple(wo), txn_len))
    n = len(py_txns)
    nk = len(key_to_idx)
    if nk == 0:
        nk = 1
    total_ops = len(keys)
    arr_type = _ctypes.c_int
    c_starts = (arr_type * len(starts))(*starts)
    c_keys = (arr_type * max(1, len(keys)))(*(keys if keys else [0]))
    c_offs = (arr_type * max(1, len(offs)))(*(offs if offs else [0]))
    c_isw = (arr_type * max(1, len(isw)))(*(isw if isw else [0]))
    c_lens = (arr_type * max(1, len(lens)))(*(lens if lens else [0]))
    return n, nk, total_ops, py_txns, (c_starts, c_keys, c_offs, c_isw, c_lens)

def _py_eval(py_txns, nk, seq):
    M = [-1] * nk
    W = [-1] * nk
    mk = 0
    for ti in seq:
        ro, wo, tl = py_txns[ti]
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
    return mk

def _c_worker(lib, cdata, n, nk, seed, deadline, alpha, T0, T1, mix):
    budget = deadline - _time.time()
    if budget <= 0.0:
        budget = 0.01
    c_starts, c_keys, c_offs, c_isw, c_lens = cdata
    out = (_ctypes.c_int * n)()
    iters = _ctypes.c_longlong(0)
    mk = lib.optimize(n, nk, c_starts, c_keys, c_offs, c_isw, c_lens,
                      int(seed), float(budget), float(T0), float(T1),
                      float(alpha), float(mix), out, _ctypes.byref(iters))
    return int(mk), list(out)

def _py_worker(py_txns, nk, n, seed, deadline, alpha, T0, T1, mix):
    rng = _random.Random(seed)
    cur = list(range(n))
    rng.shuffle(cur)

    def ev(seq):
        M = [-1] * nk
        W = [-1] * nk
        mk = 0
        aux = 0
        for ti in seq:
            ro, wo, tl = py_txns[ti]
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
    while _time.time() < deadline:
        el = _time.time() - t0
        T = T0 * (T1 / T0) ** (el / total)
        if rng.random() < mix:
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

_GLOBAL_CTX = {}

def _worker_entry(q, kind, payload, n, nk, seed, deadline, alpha, T0, T1, mix):
    try:
        if kind == "c":
            lib = payload
            res = _c_worker(lib, _GLOBAL_CTX["cdata"], n, nk, seed, deadline, alpha, T0, T1, mix)
        else:
            res = _py_worker(payload, nk, n, seed, deadline, alpha, T0, T1, mix)
        q.put(res)
    except Exception:
        try:
            q.put((10**9, list(range(n))))
        except Exception:
            pass

def _run_parallel(kind, payload, n, nk, budget, alpha, T0, T1, mix, seed_specs):
    deadline = _time.time() + budget
    count = len(seed_specs)
    results = []
    if count > 1:
        try:
            import multiprocessing as _mp
            ctx = _mp.get_context("fork")
            q = ctx.Queue()
            procs = []
            for idx, spec in enumerate(seed_specs):
                seed, t0i, t1i, mixi = spec
                p = ctx.Process(target=_worker_entry,
                                args=(q, kind, payload, n, nk, seed, deadline, alpha, t0i, t1i, mixi))
                p.daemon = True
                p.start()
                procs.append(p)
            for p in procs:
                remaining = deadline - _time.time() + 1.0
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
    if len(results) < count:
        # fill remaining in-process if multiprocessing was unavailable
        try:
            for spec in seed_specs[len(results):count]:
                seed, t0i, t1i, mixi = spec
                if kind == "c":
                    results.append(_c_worker(payload, _GLOBAL_CTX["cdata"], n, nk, seed, deadline, alpha, t0i, t1i, mixi))
                else:
                    results.append(_py_worker(payload, nk, n, seed, deadline, alpha, t0i, t1i, mixi))
        except Exception:
            pass
    valid = []
    for mk, seq in results:
        if len(seq) == n and len(set(seq)) == n and min(seq) >= 0 and max(seq) < n:
            valid.append((mk, seq))
    if not valid:
        seq = list(range(n))
        return _py_eval(payload if kind == "py" else [], nk, seq) if kind == "py" else 10**9, seq
    valid.sort(key=lambda z: z[0])
    return valid[0]

def get_best_schedule(workload, num_seqs):
    n, nk, total_ops, py_txns, cdata = _build_problem(workload)
    if n <= 1:
        seq = list(range(n))
        return workload.get_opt_seq_cost(seq), seq

    if total_ops <= 300:
        budget = 8.0
        alpha = 0.03
        base_T0 = 3.0
        base_T1 = 0.03
        base_mix = 0.8
    elif total_ops <= 600:
        budget = 2.0
        alpha = 0.0
        base_T0 = 2.5
        base_T1 = 0.05
        base_mix = 0.7
    else:
        budget = 43.0
        alpha = 0.0
        base_T0 = 2.0
        base_T1 = 0.02
        base_mix = 0.85

    try:
        cpu = _os.cpu_count() or 1
    except Exception:
        cpu = 1
    workers = max(1, min(8, cpu))
    base_seed = 777001 + total_ops * 131 + n

    lib = _get_c_lib()
    c_ok = False
    if lib is not None:
        try:
            _GLOBAL_CTX["cdata"] = cdata
            # Validate C evaluator against Python evaluator on a few permutations.
            rng = _random.Random(4321)
            c_starts, c_keys, c_offs, c_isw, c_lens = cdata
            samples = [list(range(n))]
            for _ in range(2):
                s = list(range(n))
                rng.shuffle(s)
                samples.append(s)
            for s in samples:
                c_seq = (_ctypes.c_int * n)(*s)
                mc = lib.eval_one(n, nk, c_starts, c_keys, c_offs, c_isw, c_lens, c_seq, 0.0)
                mp = _py_eval(py_txns, nk, s)
                if mc != mp:
                    c_ok = False
                    break
                c_ok = True
        except Exception:
            c_ok = False

    # Diverse parameter specs across workers.
    seed_specs = []
    if total_ops <= 300:
        t0s = [2.6, 3.0, 3.4, 2.8, 3.2, 3.6, 2.5, 3.0]
        t1s = [0.03, 0.02, 0.05, 0.03, 0.02, 0.05, 0.02, 0.04]
        mixes = [0.8, 0.75, 0.8, 0.7, 0.8, 0.8, 0.7, 0.85]
    elif total_ops <= 600:
        t0s = [2.5, 2.0, 3.0, 2.5, 2.0, 3.0, 2.5, 2.2]
        t1s = [0.05, 0.02, 0.05, 0.02, 0.05, 0.02, 0.03, 0.03]
        mixes = [0.7, 0.8, 0.7, 0.8, 0.7, 0.8, 0.75, 0.8]
    else:
        t0s = [1.8, 2.0, 2.2, 2.5, 2.0, 2.5, 1.6, 2.2]
        t1s = [0.02, 0.02, 0.02, 0.02, 0.03, 0.015, 0.02, 0.025]
        mixes = [0.85, 0.9, 0.8, 0.85, 0.95, 0.8, 0.85, 0.9]
    for wi in range(workers):
        seed_specs.append((base_seed + 1000003 * wi, t0s[wi % len(t0s)], t1s[wi % len(t1s)], mixes[wi % len(mixes)]))

    if c_ok:
        best_mk, best_seq = _run_parallel("c", lib, n, nk, budget, alpha, base_T0, base_T1, base_mix, seed_specs)
        if len(best_seq) == n and len(set(best_seq)) == n:
            actual = workload.get_opt_seq_cost(best_seq)
            if actual <= best_mk + 1:
                return actual, best_seq

    best_mk, best_seq = _run_parallel("py", py_txns, n, nk, budget, alpha, base_T0, base_T1, base_mix, seed_specs)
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
