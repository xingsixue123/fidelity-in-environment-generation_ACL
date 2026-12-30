import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import math
import os
import random
import tempfile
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


_C_SOURCE = r'''
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <math.h>

#define MAXT 1024
#define MAXOPS 256
#define MAXK 4096

static int n, nk;
static int tlen[MAXT], nops[MAXT];
static int opw[MAXT][MAXOPS], opk[MAXT][MAXOPS], opp[MAXT][MAXOPS];
static int st[MAXK][2];

static inline int cost_full(const int *seq) {
    for (int i = 0; i < nk; i++) { st[i][0] = 0; st[i][1] = 0; }
    int ms = 0;
    for (int ii = 0; ii < n; ii++) {
        int ti = seq[ii];
        int start = 1;
        int no = nops[ti];
        for (int j = 0; j < no; j++) {
            int k = opk[ti][j];
            int v = (opw[ti][j] ? st[k][0] : st[k][1]) + 2 - opp[ti][j];
            if (v > start) start = v;
        }
        int e = start + tlen[ti] - 1;
        if (e > ms) ms = e;
        for (int j = 0; j < no; j++) {
            int t = start + opp[ti][j] - 1;
            int k = opk[ti][j];
            if (t > st[k][0]) st[k][0] = t;
            if (opw[ti][j] && t > st[k][1]) st[k][1] = t;
        }
    }
    return ms;
}

static unsigned long long rng_state = 88172645463325252ULL;
static inline unsigned long long xs(void) {
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return rng_state;
}
static inline int rnd(int m) { return (int)(xs() % (unsigned long long)m); }
static inline double rndf(void) {
    return (xs() >> 11) * (1.0 / 9007199254740992.0);
}

int main(int argc, char **argv) {
    double budget = argc > 1 ? atof(argv[1]) : 10.0;
    unsigned long long seed = argc > 2 ? strtoull(argv[2], 0, 10) : 1;
    double Tstart = argc > 3 ? atof(argv[3]) : 3.0;
    rng_state = seed * 2654435761ULL + 1234567ULL;

    if (fscanf(stdin, "%d %d", &n, &nk) != 2) return 2;
    if (n > MAXT || nk > MAXK) return 3;
    for (int i = 0; i < n; i++) {
        if (fscanf(stdin, "%d %d", &tlen[i], &nops[i]) != 2) return 2;
        if (nops[i] > MAXOPS) return 3;
        for (int j = 0; j < nops[i]; j++) {
            if (fscanf(stdin, "%d %d %d", &opw[i][j], &opk[i][j], &opp[i][j]) != 3) return 2;
        }
    }

    int cur[MAXT], cand[MAXT], best[MAXT];
    for (int i = 0; i < n; i++) cur[i] = i;
    for (int i = n - 1; i > 0; i--) {
        int j = rnd(i + 1);
        int t = cur[i]; cur[i] = cur[j]; cur[j] = t;
    }
    int curc = cost_full(cur);
    int bestc = curc;
    memcpy(best, cur, sizeof(int) * n);

    clock_t t0 = clock();
    int restarts = 0;
    while ((double)(clock() - t0) / CLOCKS_PER_SEC < budget) {
        restarts++;
        if (restarts > 1) {
            for (int i = 0; i < n; i++) cur[i] = i;
            for (int i = n - 1; i > 0; i--) {
                int j = rnd(i + 1);
                int t = cur[i]; cur[i] = cur[j]; cur[j] = t;
            }
            curc = cost_full(cur);
        }
        int steps = 300000;
        for (int s = 0; s < steps; s++) {
            if ((s & 2047) == 0 && (double)(clock() - t0) / CLOCKS_PER_SEC >= budget) break;
            double frac = (double)s / steps;
            double T = Tstart * pow(0.015 / Tstart, frac);
            memcpy(cand, cur, sizeof(int) * n);
            int mv = rnd(12);
            if (mv < 4) {
                int i = rnd(n), j = rnd(n);
                if (i == j) continue;
                int t = cand[i]; cand[i] = cand[j]; cand[j] = t;
            } else if (mv < 8) {
                int i = rnd(n), j = rnd(n);
                if (i == j) continue;
                int x = cand[i];
                if (i < j) { memmove(cand + i, cand + i + 1, sizeof(int) * (j - i)); cand[j] = x; }
                else { memmove(cand + j + 1, cand + j, sizeof(int) * (i - j)); cand[j] = x; }
            } else if (mv < 10) {
                int i = rnd(n), j = rnd(n);
                if (i > j) { int t = i; i = j; j = t; }
                if (i == j) continue;
                while (i < j) { int t = cand[i]; cand[i] = cand[j]; cand[j] = t; i++; j--; }
            } else {
                int len = 2 + rnd(6);
                if (len >= n) continue;
                int i = rnd(n - len + 1), j = rnd(n - len + 1);
                if (i == j) continue;
                int block[MAXT];
                memcpy(block, cand + i, sizeof(int) * len);
                if (i < j) {
                    memmove(cand + i, cand + i + len, sizeof(int) * (j - i));
                    memcpy(cand + j, block, sizeof(int) * len);
                } else {
                    memmove(cand + j + len, cand + j, sizeof(int) * (i - j));
                    memcpy(cand + j, block, sizeof(int) * len);
                }
            }
            int c2 = cost_full(cand);
            if (c2 <= curc || rndf() < exp((curc - c2) / T)) {
                memcpy(cur, cand, sizeof(int) * n);
                curc = c2;
                if (c2 < bestc) {
                    bestc = c2;
                    memcpy(best, cur, sizeof(int) * n);
                }
            }
        }
    }
    printf("%d", bestc);
    for (int i = 0; i < n; i++) printf(" %d", best[i]);
    printf("\n");
    return 0;
}
'''


def _try_c_search(pt, nk, budget, seed, tstart):
    import subprocess
    import shutil
    compilers = ['gcc', 'cc', 'clang']
    cc = None
    for name in compilers:
        p = shutil.which(name)
        if p:
            cc = p
            break
    if cc is None:
        return None
    n = len(pt)
    try:
        workdir = tempfile.mkdtemp(prefix='txnsched_')
        cpath = os.path.join(workdir, 'sched.c')
        bpath = os.path.join(workdir, 'sched')
        with open(cpath, 'w') as f:
            f.write(_C_SOURCE)
        cp = subprocess.run([cc, '-O3', '-o', bpath, cpath, '-lm'],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            timeout=25)
        if cp.returncode != 0 or not os.path.exists(bpath):
            return None
        lines = [f"{n} {nk}"]
        for tl, rs, ws in pt:
            ops = []
            for k, c in rs:
                ops.append((0, k, 2 - c))
            for k, c, pm in ws:
                ops.append((1, k, pm + 1))
            lines.append(f"{tl} {len(ops)} " + " ".join(f"{w} {k} {p}" for w, k, p in ops))
        inp = "\n".join(lines) + "\n"
        rp = subprocess.run([bpath, str(budget), str(seed), str(tstart)],
                            input=inp, capture_output=True, text=True, timeout=budget + 15)
        if rp.returncode != 0:
            return None
        parts = rp.stdout.strip().split()
        if len(parts) != n + 1:
            return None
        bc = int(parts[0])
        seq = [int(x) for x in parts[1:]]
        if sorted(seq) != list(range(n)):
            return None
        return bc, seq
    except Exception:
        return None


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

    pt, nk = _prepare(workload)
    cost = _make_cost(pt, nk)
    total_ops = sum(len(rs) + len(ws) for _, rs, ws in pt)

    if total_ops > 800:
        budget = 30.0
        tstart = 4.0
    else:
        budget = 11.0
        tstart = 2.5

    t0 = time.monotonic()
    res = _try_c_search(pt, nk, budget * 0.75, 12345 + n, tstart)
    if res is not None:
        c, seq = res
        if cost(seq) == c:
            return c, seq

    # Pure Python fallback
    best_seq = list(range(n))
    best_cost = cost(best_seq)
    try:
        gs = _greedy_seq(pt, nk)
        gc = cost(gs)
        if gc < best_cost:
            best_cost = gc
            best_seq = gs
    except Exception:
        pass
    rng = random.Random(12345 + n * 131 + total_ops)
    end_time = t0 + budget
    cycle_len = 3.0
    while time.monotonic() < end_time:
        remaining = end_time - time.monotonic()
        clen = min(cycle_len, remaining)
        if clen <= 0:
            break
        cur = best_seq[:]
        if rng.random() < 0.7:
            rng.shuffle(cur)
        cur_cost = cost(cur)
        cyc_t0 = time.monotonic()
        steps = 0
        while True:
            now = time.monotonic()
            if now >= end_time:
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
