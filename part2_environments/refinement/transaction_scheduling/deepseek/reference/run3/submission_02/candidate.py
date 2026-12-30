import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import hashlib
import math
import os
import sys
import time
import tempfile
import subprocess
import ctypes

_C_SOURCE = r"""#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
#ifdef _OPENMP
#include <omp.h>
#endif

static int N, K;
static const int *lens_g, *op_off_g, *op_cnt_g, *op_isw_g, *op_key_g, *op_pos_g;

static inline double now_sec(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec * 1e-9;
}
static inline unsigned long long xr(unsigned long long *st) {
    unsigned long long x = *st; x ^= x << 13; x ^= x >> 7; x ^= x << 17; *st = x; return x;
}
static inline int ri(unsigned long long *st, int m) { return (int)(xr(st) % (unsigned long long)m); }
static inline double rd(unsigned long long *st) { return (xr(st) >> 11) * (1.0 / 9007199254740992.0); }

static inline int cost_seq(const int *seq, int *M, int *W, unsigned char *Lt) {
    memset(M, 0, (size_t)K * sizeof(int));
    memset(W, 0, (size_t)K * sizeof(int));
    memset(Lt, 0, (size_t)K);
    int total = 0;
    for (int si = 0; si < N; si++) {
        int idx = seq[si];
        int s = 1;
        int off = op_off_g[idx], cnt = op_cnt_g[idx];
        for (int j = 0; j < cnt; j++) {
            int o = off + j;
            int isw = op_isw_g[o], key = op_key_g[o], pos = op_pos_g[o];
            int m = M[key];
            if (m) {
                int req;
                if (isw || Lt[key]) req = m - pos + 2;
                else if (W[key]) req = W[key] - pos + 2;
                else req = 1;
                if (req > s) s = req;
            }
        }
        int end = s + lens_g[idx] - 1;
        if (end > total) total = end;
        for (int j = 0; j < cnt; j++) {
            int o = off + j;
            int isw = op_isw_g[o], key = op_key_g[o], pos = op_pos_g[o];
            int t = s + pos - 1;
            if (t > M[key]) { M[key] = t; Lt[key] = (unsigned char)isw; }
            else if (t == M[key]) { Lt[key] = (unsigned char)isw; }
            if (isw && t > W[key]) W[key] = t;
        }
    }
    return total;
}

static void run_sa(int tid, double deadline, double t_start, double budget, unsigned long long seed0,
                   int *out_best, int *out_cost) {
    int *M = (int*)malloc((size_t)K * sizeof(int));
    int *W = (int*)malloc((size_t)K * sizeof(int));
    unsigned char *Lt = (unsigned char*)malloc((size_t)K);
    int *seq = (int*)malloc((size_t)N * sizeof(int));
    int *old = (int*)malloc((size_t)N * sizeof(int));
    int *bestseq = (int*)malloc((size_t)N * sizeof(int));
    unsigned long long st = seed0 * 1000003ULL + (unsigned long long)(tid + 1) * 998244353ULL + 17;
    for (int i = 0; i < N; i++) seq[i] = i;
    for (int i = N - 1; i > 0; i--) { int j = ri(&st, i + 1); int t = seq[i]; seq[i] = seq[j]; seq[j] = t; }
    int cur = cost_seq(seq, M, W, Lt);
    int best = cur;
    memcpy(bestseq, seq, (size_t)N * sizeof(int));
    static const double t0s[20] = {0.8,1.5,2.0,3.0,4.0,6.0,8.0,10.0,12.0,16.0,2.0,5.0,7.0,1.2,2.5,3.5,4.5,6.5,9.0,14.0};
    double t0 = t0s[tid % 20];
    double t1 = (tid % 5 == 0) ? 0.1 : 0.02;
    int reheat = (tid % 6 == 5);
    int cycles = 2 + (tid % 3);
    long long it = 0;
    double temp = t0;
    while (1) {
        if ((it & 255) == 0) {
            double now = now_sec();
            if (now >= deadline) break;
            double frac = (now - t_start) / budget;
            if (frac > 1.0) frac = 1.0;
            if (reheat) {
                double ph = frac * cycles;
                ph -= (double)(long long)ph;
                temp = t0 * pow(t1 / t0, ph);
            } else {
                temp = t0 * pow(t1 / t0, frac);
            }
        }
        it++;
        memcpy(old, seq, (size_t)N * sizeof(int));
        int mt = (int)(xr(&st) % 100);
        int i, j, tmp;
        if (mt < 45) {
            i = ri(&st, N); j = ri(&st, N);
            tmp = seq[i]; seq[i] = seq[j]; seq[j] = tmp;
        } else if (mt < 80) {
            i = ri(&st, N); j = ri(&st, N);
            int x = seq[i];
            if (i < j) { memmove(&seq[i], &seq[i+1], (size_t)(j-i) * sizeof(int)); seq[j] = x; }
            else if (i > j) { memmove(&seq[j+1], &seq[j], (size_t)(i-j) * sizeof(int)); seq[j] = x; }
        } else if (mt < 93) {
            i = ri(&st, N); j = ri(&st, N);
            if (i > j) { tmp = i; i = j; j = tmp; }
            while (i < j) { tmp = seq[i]; seq[i] = seq[j]; seq[j] = tmp; i++; j--; }
        } else {
            int bl = 2 + ri(&st, 3);
            if (bl < N) {
                i = ri(&st, N - bl + 1); j = ri(&st, N - bl + 1);
                if (i != j) {
                    int block[8];
                    for (int q = 0; q < bl; q++) block[q] = seq[i+q];
                    if (i < j) {
                        memmove(&seq[i], &seq[i+bl], (size_t)(j-i) * sizeof(int));
                        for (int q = 0; q < bl; q++) seq[j+q] = block[q];
                    } else {
                        memmove(&seq[j+bl], &seq[j], (size_t)(i-j) * sizeof(int));
                        for (int q = 0; q < bl; q++) seq[j+q] = block[q];
                    }
                }
            }
        }
        int v = cost_seq(seq, M, W, Lt);
        if (v <= cur || rd(&st) < exp((cur - v) / temp)) {
            cur = v;
            if (v < best) { best = v; memcpy(bestseq, seq, (size_t)N * sizeof(int)); }
        } else {
            memcpy(seq, old, (size_t)N * sizeof(int));
        }
    }
    memcpy(out_best, bestseq, (size_t)N * sizeof(int));
    *out_cost = best;
    free(M); free(W); free(Lt); free(seq); free(old); free(bestseq);
}

static void run_lns(int tid, double deadline, double budget, unsigned long long seed0,
                    int *out_best, int *out_cost) {
    int *M = (int*)malloc((size_t)K * sizeof(int));
    int *W = (int*)malloc((size_t)K * sizeof(int));
    unsigned char *Lt = (unsigned char*)malloc((size_t)K);
    int *seq = (int*)malloc((size_t)N * sizeof(int));
    int *bestseq = (int*)malloc((size_t)N * sizeof(int));
    int *work = (int*)malloc((size_t)N * sizeof(int));
    int *tmp = (int*)malloc((size_t)N * sizeof(int));
    int *removed = (int*)malloc(64 * sizeof(int));
    int *rem_idx = (int*)malloc(64 * sizeof(int));
    unsigned long long st = seed0 * 1000003ULL + (unsigned long long)(tid + 1) * 998244353ULL + 31;
    for (int i = 0; i < N; i++) seq[i] = i;
    for (int i = N - 1; i > 0; i--) { int j = ri(&st, i + 1); int t = seq[i]; seq[i] = seq[j]; seq[j] = t; }
    int cur = cost_seq(seq, M, W, Lt);
    int best = cur;
    memcpy(bestseq, seq, (size_t)N * sizeof(int));
    int maxk_choices[4] = {3, 6, 10, 16};
    int maxk = maxk_choices[tid % 4];
    if (maxk > N - 1) maxk = N - 1;
    long long iters = 0;
    while (1) {
        if ((iters & 15) == 0 && now_sec() >= deadline) break;
        iters++;
        memcpy(work, seq, (size_t)N * sizeof(int));
        int wlen = N;
        int k = 2 + ri(&st, (maxk > 1) ? (maxk - 1) : 1);
        if (k > N - 1) k = N - 1;
        if (ri(&st, 100) < 40) {
            int start = ri(&st, N - k + 1);
            for (int q = 0; q < k; q++) rem_idx[q] = start + q;
        } else {
            for (int q = 0; q < k; q++) {
                int p, ok;
                do {
                    p = ri(&st, N); ok = 1;
                    for (int z = 0; z < q; z++) if (rem_idx[z] == p) { ok = 0; break; }
                } while (!ok);
                rem_idx[q] = p;
            }
        }
        for (int a = 0; a < k; a++) for (int b = a + 1; b < k; b++)
            if (rem_idx[a] < rem_idx[b]) { int t = rem_idx[a]; rem_idx[a] = rem_idx[b]; rem_idx[b] = t; }
        for (int a = 0; a < k; a++) {
            int pos = rem_idx[a];
            removed[a] = work[pos];
            memmove(&work[pos], &work[pos+1], (size_t)(wlen - pos - 1) * sizeof(int));
            wlen--;
        }
        for (int a = k - 1; a > 0; a--) {
            int b = ri(&st, a + 1);
            int t = removed[a]; removed[a] = removed[b]; removed[b] = t;
        }
        for (int a = 0; a < k; a++) {
            int x = removed[a];
            int tail = k - 1 - a;
            int bestpos = 0, bestval = 1 << 30;
            for (int pos = 0; pos <= wlen; pos++) {
                memcpy(tmp, work, (size_t)pos * sizeof(int));
                tmp[pos] = x;
                memcpy(&tmp[pos+1], &work[pos], (size_t)(wlen - pos) * sizeof(int));
                for (int q = 0; q < tail; q++) tmp[wlen + 1 + q] = removed[a + 1 + q];
                int v = cost_seq(tmp, M, W, Lt);
                if (v < bestval) { bestval = v; bestpos = pos; }
            }
            memcpy(tmp, work, (size_t)bestpos * sizeof(int));
            tmp[bestpos] = x;
            memcpy(&tmp[bestpos+1], &work[bestpos], (size_t)(wlen - bestpos) * sizeof(int));
            memcpy(work, tmp, (size_t)(wlen + 1) * sizeof(int));
            wlen++;
        }
        int nv = cost_seq(work, M, W, Lt);
        int accept = 0;
        if (nv <= cur) accept = 1;
        else if (tid % 5 == 0 && nv <= cur + 1) accept = 1;
        else if (tid % 5 == 1 && nv <= cur + 2) accept = 1;
        else if (tid % 7 == 3 && rd(&st) < exp((double)(cur - nv) / 0.5)) accept = 1;
        if (accept) {
            memcpy(seq, work, (size_t)N * sizeof(int));
            cur = nv;
            if (nv < best) { best = nv; memcpy(bestseq, seq, (size_t)N * sizeof(int)); }
        } else if ((iters & 511) == 0) {
            memcpy(seq, bestseq, (size_t)N * sizeof(int));
            int kicks = 2 + ri(&st, 6);
            for (int q = 0; q < kicks; q++) {
                int a = ri(&st, N), b = ri(&st, N);
                int t = seq[a]; seq[a] = seq[b]; seq[b] = t;
            }
            cur = cost_seq(seq, M, W, Lt);
        }
    }
    memcpy(out_best, bestseq, (size_t)N * sizeof(int));
    *out_cost = best;
    free(M); free(W); free(Lt); free(seq); free(bestseq); free(work); free(tmp); free(removed); free(rem_idx);
}

int search_workload(int n, int K_, const int *lens,
                    const int *op_off, const int *op_cnt,
                    const int *op_isw, const int *op_key, const int *op_pos,
                    double seconds, unsigned long long seed, int nthreads, int sparse,
                    int *out_seq) {
    if (n <= 0 || K_ <= 0 || K_ > 2048) return -1;
    if (nthreads < 1) nthreads = 1;
    if (nthreads > 64) nthreads = 64;
    N = n; K = K_;
    lens_g = lens; op_off_g = op_off; op_cnt_g = op_cnt;
    op_isw_g = op_isw; op_key_g = op_key; op_pos_g = op_pos;
    double t_start = now_sec();
    double deadline = t_start + seconds;
    int *all_best = (int*)malloc((size_t)nthreads * (size_t)n * sizeof(int));
    int *all_cost = (int*)malloc((size_t)nthreads * sizeof(int));
    int n_lns;
    if (nthreads == 1) n_lns = sparse ? 1 : 0;
    else if (sparse) n_lns = (nthreads * 18) / 22;
    else n_lns = (nthreads * 2) / 22;
    if (n_lns > nthreads) n_lns = nthreads;
    if (n_lns < 0) n_lns = 0;
#ifdef _OPENMP
    #pragma omp parallel for schedule(dynamic, 1) num_threads(nthreads)
#endif
    for (int tid = 0; tid < nthreads; tid++) {
        int *ob = all_best + (size_t)tid * (size_t)n;
        int oc = 0;
        if (tid < n_lns) {
            run_lns(tid, deadline, seconds, seed, ob, &oc);
        } else {
            run_sa(tid, deadline, t_start, seconds, seed, ob, &oc);
        }
        all_cost[tid] = oc;
    }
    int best_tid = 0;
    for (int t = 1; t < nthreads; t++) if (all_cost[t] < all_cost[best_tid]) best_tid = t;
    memcpy(out_seq, all_best + (size_t)best_tid * (size_t)n, (size_t)n * sizeof(int));
    int best_cost = all_cost[best_tid];
    free(all_best); free(all_cost);
    return best_cost;
}
"""

_C_LIB = None
_C_TRIED = False
_C_HAS_OMP = False


def _get_c_lib():
    global _C_LIB, _C_TRIED, _C_HAS_OMP
    if _C_TRIED:
        return _C_LIB
    _C_TRIED = True
    try:
        tmpdir = tempfile.mkdtemp(prefix="sched_c_")
        cpath = os.path.join(tmpdir, "sched.c")
        spath = os.path.join(tmpdir, "sched.so")
        with open(cpath, "w") as f:
            f.write(_C_SOURCE)
        attempts = [
            (["-O3", "-fopenmp", "-shared", "-fPIC"], True),
            (["-O3", "-shared", "-fPIC"], False),
        ]
        for flags, is_omp in attempts:
            try:
                r = subprocess.run(
                    ["gcc"] + flags + [cpath, "-o", spath, "-lm"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=20,
                )
                if r.returncode == 0 and os.path.exists(spath):
                    lib = ctypes.CDLL(spath)
                    lib.search_workload.restype = ctypes.c_int
                    lib.search_workload.argtypes = [
                        ctypes.c_int,
                        ctypes.c_int,
                        ctypes.POINTER(ctypes.c_int),
                        ctypes.POINTER(ctypes.c_int),
                        ctypes.POINTER(ctypes.c_int),
                        ctypes.POINTER(ctypes.c_int),
                        ctypes.POINTER(ctypes.c_int),
                        ctypes.POINTER(ctypes.c_int),
                        ctypes.c_double,
                        ctypes.c_ulonglong,
                        ctypes.c_int,
                        ctypes.c_int,
                        ctypes.POINTER(ctypes.c_int),
                    ]
                    _C_LIB = lib
                    _C_HAS_OMP = is_omp
                    break
            except Exception:
                pass
    except Exception:
        pass
    return _C_LIB


def _canonicalize(txns):
    n = len(txns)
    txn_ops = []
    for t in txns:
        ops = [(1 if op[0] == "w" else 0, op[1], op[2], op[3]) for op in t]
        ops.sort(key=lambda x: x[2])
        txn_ops.append(ops)
    key_txn = {}
    for ti, ops in enumerate(txn_ops):
        for isw, key, pos, ln in ops:
            d = key_txn.get(key)
            if d is None:
                d = {}
                key_txn[key] = d
            d.setdefault(ti, []).append((isw, pos))
    keys = list(key_txn.keys())
    raw = {}
    for k in keys:
        pats = [tuple(sorted(pl)) for pl in key_txn[k].values()]
        pats.sort()
        raw[k] = tuple(pats)
    uniq = sorted(set(raw.values()))
    mp = {v: i for i, v in enumerate(uniq)}
    kc = {k: mp[v] for k, v in raw.items()}
    txc = [0] * n
    for _ in range(60):
        tsigs = []
        for ops in txn_ops:
            ln = ops[0][3] if ops else 0
            tsigs.append((ln, tuple((isw, pos, kc[key]) for isw, key, pos, _ln in ops)))
        uniq = sorted(set(tsigs))
        mp = {v: i for i, v in enumerate(uniq)}
        ntxc = [mp[s] for s in tsigs]
        ksigs = []
        for k in keys:
            items = [(ntxc[ti], tuple(sorted(pl))) for ti, pl in key_txn[k].items()]
            items.sort()
            ksigs.append((k, tuple(items)))
        uniq2 = sorted(set(s for _k, s in ksigs))
        mp2 = {v: i for i, v in enumerate(uniq2)}
        nkc = {k: mp2[s] for k, s in ksigs}
        if ntxc == txc and nkc == kc:
            txc, kc = ntxc, nkc
            break
        txc, kc = ntxc, nkc
    order = sorted(
        range(n),
        key=lambda i: (
            txc[i],
            tuple((isw, pos, kc[key]) for isw, key, pos, _ln in txn_ops[i]),
        ),
    )
    key_order = sorted(
        keys,
        key=lambda k: (
            kc[k],
            tuple(sorted((txc[ti], tuple(sorted(pl))) for ti, pl in key_txn[k].items())),
        ),
    )
    kmap = {k: i for i, k in enumerate(key_order)}
    canon_ops = []
    for ti in order:
        ops = [(isw, kmap[key], pos, ln) for isw, key, pos, ln in txn_ops[ti]]
        canon_ops.append(ops)
    return canon_ops, order


def _build_problem(canon_ops):
    n = len(canon_ops)
    lens = [ops[0][3] if ops else 0 for ops in canon_ops]
    key_txns = {}
    for ti, ops in enumerate(canon_ops):
        for isw, key, pos, ln in ops:
            s = key_txns.get(key)
            if s is None:
                s = set()
                key_txns[key] = s
            s.add(ti)
    remap = {}
    for k, s in key_txns.items():
        if len(s) > 1:
            remap[k] = len(remap)
    K = len(remap)
    comp = []
    for ops in canon_ops:
        arr = []
        for isw, key, pos, ln in ops:
            kk = remap.get(key)
            if kk is not None:
                arr.append((isw, kk, pos))
        comp.append(arr)
    key_info = {}
    for ti, ops in enumerate(comp):
        for isw, kk, pos in ops:
            d = key_info.get(kk)
            if d is None:
                d = {}
                key_info[kk] = d
            d[ti] = d.get(ti, 0) | isw
    conf = set()
    for kk, d in key_info.items():
        items = list(d.items())
        L = len(items)
        for a in range(L):
            ti, wi = items[a]
            for b in range(a + 1, L):
                tj, wj = items[b]
                if wi or wj:
                    conf.add((ti, tj) if ti < tj else (tj, ti))
    total_pairs = n * (n - 1) // 2 if n > 1 else 1
    density = len(conf) / total_pairs if total_pairs else 0.0
    return n, K, lens, comp, density


def _c_search(n, K, lens, comp, seconds, sparse, seed=12345):
    lib = _get_c_lib()
    if lib is None or n <= 0 or K > 2048:
        return None
    off = []
    cnt = []
    isw = []
    keys = []
    poss = []
    for ops in comp:
        off.append(len(isw))
        cnt.append(len(ops))
        for a, k, p in ops:
            isw.append(a)
            keys.append(k)
            poss.append(p)
    A = lambda x: (ctypes.c_int * len(x))(*x)
    out = (ctypes.c_int * n)()
    try:
        cpu = len(os.sched_getaffinity(0))
    except Exception:
        cpu = os.cpu_count() or 1
    nthreads = max(1, min(22, cpu))
    if not _C_HAS_OMP:
        nthreads = 1
    try:
        res = lib.search_workload(
            n, K, A(lens), A(off), A(cnt), A(isw), A(keys), A(poss),
            float(seconds), int(seed), int(nthreads), int(sparse), out
        )
    except Exception:
        return None
    if res < 0:
        return None
    return list(out)


def _numpy_search(n, K, lens, comp, seconds, seed=1):
    try:
        import numpy as np
    except Exception:
        return None
    if n <= 1:
        return list(range(n))
    maxlen = max(lens) if lens else 0
    if n * maxlen < 15000:
        dt = np.int16
        NEG = -30000
    else:
        dt = np.int32
        NEG = -1000000000
    Wm = np.full((n, n), NEG, dtype=dt)
    np.fill_diagonal(Wm, 0)
    key_ops = {}
    for ti, ops in enumerate(comp):
        for isw, kk, pos in ops:
            key_ops.setdefault(kk, []).append((ti, isw, pos))
    for kk, ops in key_ops.items():
        L = len(ops)
        for a in range(L):
            i, wi, pi = ops[a]
            for b in range(L):
                if a == b:
                    continue
                j, wj, pj = ops[b]
                if i == j:
                    continue
                if wi or wj:
                    v = pi - pj + 1
                    if v > Wm[i, j]:
                        Wm[i, j] = v
    Wflat = np.ascontiguousarray(Wm.ravel())
    lens_np = np.array(lens, dtype=np.int32)
    rng = np.random.default_rng(seed)
    seq = rng.permutation(n).astype(np.int32)
    B = 128

    def batch_cost(P):
        t = np.zeros((P.shape[0], n), dtype=np.int32)
        t[:, 0] = 1
        Pn = P * n
        for k in range(1, n):
            cur = P[:, k]
            w = Wflat[Pn[:, :k] + cur[:, None]]
            mx = (t[:, :k] + w).max(axis=1)
            np.maximum(mx, 1, out=mx)
            t[:, k] = mx
        return (t + lens_np[P] - 1).max(axis=1)

    cur = int(batch_cost(seq[None, :])[0])
    best = cur
    bestseq = seq.copy()
    Krow = np.arange(n, dtype=np.int32)[None, :]
    rows = np.arange(B)
    t0 = time.time()
    deadline = t0 + seconds
    import random as _random
    pyrng = _random.Random(seed)
    while True:
        now = time.time()
        if now >= deadline:
            break
        frac = (now - t0) / seconds
        temp = 2.0 * ((0.02 / 2.0) ** frac)
        cand = np.tile(seq, (B, 1))
        typ = rng.random(B)
        ii = rng.integers(0, n, size=B, dtype=np.int32)
        jj = rng.integers(0, n, size=B, dtype=np.int32)
        m1 = typ < 0.45
        if m1.any():
            r = rows[m1]
            a = ii[m1]
            b = jj[m1]
            tmp = cand[r, a].copy()
            cand[r, a] = cand[r, b]
            cand[r, b] = tmp
        m2 = (typ >= 0.45) & (typ < 0.80)
        if m2.any():
            I = ii[m2][:, None]
            J = jj[m2][:, None]
            order = np.where(
                I < J,
                np.where((Krow >= I) & (Krow < J), Krow + 1, np.where(Krow == J, I, Krow)),
                np.where(
                    I > J,
                    np.where((Krow > J) & (Krow <= I), Krow - 1, np.where(Krow == J, I, Krow)),
                    Krow,
                ),
            )
            cand[m2] = np.take_along_axis(cand[m2], order.astype(np.intp), axis=1)
        m3 = (typ >= 0.80) & (typ < 0.94)
        if m3.any():
            I = ii[m3][:, None]
            J = jj[m3][:, None]
            lo = np.minimum(I, J)
            hi = np.maximum(I, J)
            order = np.where((Krow >= lo) & (Krow <= hi), lo + hi - Krow, Krow)
            cand[m3] = np.take_along_axis(cand[m3], order.astype(np.intp), axis=1)
        m4 = typ >= 0.94
        if m4.any():
            r = rows[m4]
            a = ii[m4]
            b = jj[m4]
            tmp = cand[r, a].copy()
            cand[r, a] = cand[r, b]
            cand[r, b] = tmp
            cntm = int(m4.sum())
            i2 = rng.integers(0, n, size=cntm, dtype=np.int32)
            j2 = rng.integers(0, n, size=cntm, dtype=np.int32)
            tmp = cand[r, i2].copy()
            cand[r, i2] = cand[r, j2]
            cand[r, j2] = tmp
        vals = batch_cost(cand)
        mn = int(vals.min())
        if mn <= cur:
            if mn == cur:
                idxs = np.flatnonzero(vals == mn)
                bi = int(idxs[rng.integers(0, len(idxs))])
            else:
                bi = int(np.argmin(vals))
            seq = cand[bi].copy()
            cur = mn
            if mn < best:
                best = mn
                bestseq = seq.copy()
        elif pyrng.random() < math.exp((cur - mn) / temp):
            bi = int(np.argmin(vals))
            seq = cand[bi].copy()
            cur = mn
    return list(map(int, bestseq))


def _py_search(n, lens, comp, seconds, seed=1):
    K = 0
    for ops in comp:
        for _a, k, _p in ops:
            if k + 1 > K:
                K = k + 1
    comp_t = [tuple(ops) for ops in comp]

    def cost(seq):
        M = [0] * K
        W = [0] * K
        Lt = [0] * K
        total = 0
        for idx in seq:
            s = 1
            for isw, key, pos in comp_t[idx]:
                m = M[key]
                if m:
                    if isw or Lt[key]:
                        req = m - pos + 2
                    elif W[key]:
                        req = W[key] - pos + 2
                    else:
                        req = 1
                    if req > s:
                        s = req
            end = s + lens[idx] - 1
            if end > total:
                total = end
            for isw, key, pos in comp_t[idx]:
                t = s + pos - 1
                if t > M[key]:
                    M[key] = t
                    Lt[key] = isw
                elif t == M[key]:
                    Lt[key] = isw
                if isw and t > W[key]:
                    W[key] = t
        return total

    if n <= 1:
        return list(range(n))
    rng = random.Random(seed)
    seq = list(range(n))
    rng.shuffle(seq)
    cur = cost(seq)
    best = cur
    bestseq = seq[:]
    t0 = time.time()
    deadline = t0 + seconds
    Lmax = max(lens) if lens else 1
    it = 0
    while True:
        if (it & 63) == 0:
            now = time.time()
            if now >= deadline:
                break
            frac = (now - t0) / seconds
            temp = max(0.02, (0.03 * max(cur, 10)) * ((0.02) ** frac))
        it += 1
        new = seq[:]
        r = rng.random()
        if r < 0.45:
            i = rng.randrange(n)
            j = rng.randrange(n)
            new[i], new[j] = new[j], new[i]
        elif r < 0.80:
            i = rng.randrange(n)
            j = rng.randrange(n)
            x = new.pop(i)
            new.insert(j, x)
        elif r < 0.94:
            i = rng.randrange(n)
            j = rng.randrange(n)
            if i > j:
                i, j = j, i
            new[i:j + 1] = reversed(new[i:j + 1])
        else:
            bl = 2 + rng.randrange(2)
            if bl < n:
                i = rng.randrange(n - bl + 1)
                j = rng.randrange(n - bl + 1)
                if i != j:
                    block = new[i:i + bl]
                    del new[i:i + bl]
                    if i < j:
                        j -= bl
                    new[j:j] = block
        v = cost(new)
        if v <= cur or rng.random() < math.exp((cur - v) / temp):
            seq = new
            cur = v
            if v < best:
                best = v
                bestseq = new[:]
    return bestseq


def get_best_schedule(workload, num_seqs):
    """
    Get optimal schedule using adaptive search over canonicalized input.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    txns = workload.txns
    n = len(txns)
    if n <= 1:
        seq = list(range(n))
        return workload.get_opt_seq_cost(seq), seq
    try:
        canon_ops, order = _canonicalize(txns)
    except Exception:
        order = list(range(n))
        canon_ops = [[(1 if op[0] == "w" else 0, op[1], op[2], op[3]) for op in t] for t in txns]
    n2, K, lens, comp, density = _build_problem(canon_ops)
    total_ops = sum(len(t) for t in txns)
    if density >= 0.6:
        budget = 22.0
    elif total_ops < 300:
        budget = 12.0
    else:
        budget = 4.0
    sparse = 1 if density < 0.6 else 0
    canon_seq = None
    try:
        canon_seq = _c_search(n2, K, lens, comp, budget, sparse, seed=12345)
    except Exception:
        canon_seq = None
    if canon_seq is None:
        try:
            canon_seq = _numpy_search(n2, K, lens, comp, budget, seed=1)
        except Exception:
            canon_seq = None
    if canon_seq is None:
        canon_seq = _py_search(n2, lens, comp, budget, seed=1)
    schedule = [order[i] for i in canon_seq]
    return workload.get_opt_seq_cost(schedule), schedule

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
