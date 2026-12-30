import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import ctypes
import os
import subprocess
import tempfile
import time

_C_SRC = r"""
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include <time.h>

static int g_n=0, g_K=0;
static int *g_len=NULL, *g_off=NULL, *g_isw=NULL, *g_key=NULL, *g_pos=NULL;

void init_ctx(int n, int K, const int* len, const int* off, const int* isw, const int* key, const int* pos) {
    if(g_len){free(g_len);free(g_off);free(g_isw);free(g_key);free(g_pos);}
    g_n=n; g_K=K;
    int total_ops = off[n];
    g_len=(int*)malloc(sizeof(int)*n);
    g_off=(int*)malloc(sizeof(int)*(n+1));
    g_isw=(int*)malloc(sizeof(int)*total_ops);
    g_key=(int*)malloc(sizeof(int)*total_ops);
    g_pos=(int*)malloc(sizeof(int)*total_ops);
    memcpy(g_len,len,sizeof(int)*n);
    memcpy(g_off,off,sizeof(int)*(n+1));
    memcpy(g_isw,isw,sizeof(int)*total_ops);
    memcpy(g_key,key,sizeof(int)*total_ops);
    memcpy(g_pos,pos,sizeof(int)*total_ops);
}

static inline int eval_order(const int* order, int n, int* max_t, int* max_wt, int* last_w) {
    int K=g_K;
    const int NEG=-1000000000;
    for(int i=0;i<K;i++){ max_t[i]=NEG; max_wt[i]=NEG; last_w[i]=0; }
    int total=0;
    for(int oi=0; oi<n; oi++) {
        int tid=order[oi];
        int start=1;
        int b=g_off[tid], e=g_off[tid+1];
        for(int j=b;j<e;j++){
            int k=g_key[j], isw=g_isw[j], pos=g_pos[j];
            int mt=max_t[k];
            if(mt!=NEG){
                int v;
                if(last_w[k] || isw) v = mt + 2 - pos;
                else {
                    int mw=max_wt[k];
                    v = (mw!=NEG) ? (mw + 2 - pos) : (1 - pos);
                }
                if(v>start) start=v;
            }
        }
        int end = start + g_len[tid] - 1;
        if(end>total) total=end;
        for(int j=b;j<e;j++){
            int k=g_key[j], isw=g_isw[j], pos=g_pos[j];
            int t=start+pos-1;
            if(t>=max_t[k]){ max_t[k]=t; last_w[k]=isw; }
            if(isw && t>max_wt[k]) max_wt[k]=t;
        }
    }
    return total;
}

static double now_sec(void){
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + ts.tv_nsec*1e-9;
}

#define RNG_DECL uint64_t s=(uint64_t)seed*6364136223846793005ULL+1442695040888963407ULL;
#define RND ((s=s*6364136223846793005ULL+1442695040888963407ULL),((s>>33)&0x7fffffff))

static inline void do_insert(int* cur, int a, int b){
    int x=cur[a];
    if(a<b){ for(int i=a;i<b;i++) cur[i]=cur[i+1]; cur[b]=x; }
    else { for(int i=a;i>b;i--) cur[i]=cur[i-1]; cur[b]=x; }
}

/* LAHC search */
static int run_lahc(double seconds, int seed, int L, int wi, int ws, int wb, int wrev, int* out) {
    int n=g_n, K=g_K;
    int *cur=malloc(sizeof(int)*n), *cand=malloc(sizeof(int)*n), *best=malloc(sizeof(int)*n);
    int *hist=malloc(sizeof(int)*L);
    int *max_t=malloc(sizeof(int)*K), *max_wt=malloc(sizeof(int)*K), *last_w=malloc(sizeof(int)*K);
    RNG_DECL
    for(int i=0;i<n;i++) cur[i]=i;
    for(int i=n-1;i>0;i--){ int j=RND%(i+1); int t=cur[i];cur[i]=cur[j];cur[j]=t; }
    int curc=eval_order(cur,n,max_t,max_wt,last_w);
    int bestc=curc; memcpy(best,cur,sizeof(int)*n);
    for(int i=0;i<L;i++) hist[i]=curc;
    int W=wi+ws+wb+wrev; if(W<=0) W=1;
    double t0=now_sec(); int it=0, idx=0;
    while(1){
        if((it&255)==0 && now_sec()-t0>=seconds) break;
        it++;
        memcpy(cand,cur,sizeof(int)*n);
        int r=RND%W, a=RND%n, b=RND%n;
        if(a==b) continue;
        if(r<wi){
            do_insert(cand,a,b);
        } else if(r<wi+ws){
            int t=cand[a]; cand[a]=cand[b]; cand[b]=t;
        } else if(r<wi+ws+wb){
            int len=2+(RND%4); if(len>=n) len=n-1;
            int aa=RND%(n-len+1), bb=RND%(n-len+1); if(aa==bb) continue;
            int buf[8]; for(int i=0;i<len;i++) buf[i]=cand[aa+i];
            if(aa<bb){ for(int i=aa;i<bb;i++) cand[i]=cand[i+len]; for(int i=0;i<len;i++) cand[bb+i]=buf[i]; }
            else { for(int i=aa+len-1;i>=len+bb;i--) cand[i]=cand[i-len]; for(int i=0;i<len;i++) cand[bb+i]=buf[i]; }
        } else {
            int len=2+(RND%5); if(len>=n) len=n-1;
            int aa=RND%(n-len+1);
            for(int i=0;i<len/2;i++){ int t=cand[aa+i]; cand[aa+i]=cand[aa+len-1-i]; cand[aa+len-1-i]=t; }
        }
        int c=eval_order(cand,n,max_t,max_wt,last_w);
        if(c<=hist[idx] || c<=curc){
            memcpy(cur,cand,sizeof(int)*n); curc=c;
            if(c<bestc){ bestc=c; memcpy(best,cand,sizeof(int)*n); }
        }
        if(curc<hist[idx]) hist[idx]=curc;
        idx++; if(idx>=L) idx=0;
    }
    memcpy(out,best,sizeof(int)*n);
    free(cur);free(cand);free(best);free(hist);free(max_t);free(max_wt);free(last_w);
    return bestc;
}

/* Iterated greedy with large randomized destruction */
static int run_ig(double seconds, int seed, int dmin, int dmax, double Temp, int* out) {
    int n=g_n, K=g_K;
    if(dmax>=n) dmax=n-1;
    if(dmin<1) dmin=1;
    if(dmin>dmax) dmin=dmax;
    int *cur=malloc(sizeof(int)*n), *prev=malloc(sizeof(int)*n), *best=malloc(sizeof(int)*n);
    int *tmp=malloc(sizeof(int)*n);
    int *removed=malloc(sizeof(int)*(dmax+1));
    int *max_t=malloc(sizeof(int)*K), *max_wt=malloc(sizeof(int)*K), *last_w=malloc(sizeof(int)*K);
    RNG_DECL
    for(int i=0;i<n;i++) cur[i]=i;
    for(int i=n-1;i>0;i--){ int j=RND%(i+1); int t=cur[i];cur[i]=cur[j];cur[j]=t; }
    int curc=eval_order(cur,n,max_t,max_wt,last_w);
    int bestc=curc; memcpy(best,cur,sizeof(int)*n);
    double t0=now_sec(); int it=0;
    while(1){
        if((it&63)==0 && now_sec()-t0>=seconds) break;
        it++;
        int d=dmin + (RND%(dmax-dmin+1));
        memcpy(prev,cur,sizeof(int)*n);
        for(int q=0;q<d;q++){
            int p=RND%(n-q);
            removed[q]=cur[p];
            for(int i=p;i<n-q-1;i++) cur[i]=cur[i+1];
        }
        for(int q=d-1;q>0;q--){ int j=RND%(q+1); int tt=removed[q];removed[q]=removed[j];removed[j]=tt; }
        for(int q=0;q<d;q++){
            int t=removed[q];
            int m=n-d+q;
            int bp=0, bc=0x7fffffff;
            for(int p=0;p<=m;p++){
                if(p>0) memcpy(tmp,cur,sizeof(int)*p);
                tmp[p]=t;
                if(m>p) memcpy(tmp+p+1,cur+p,sizeof(int)*(m-p));
                int c=eval_order(tmp,m+1,max_t,max_wt,last_w);
                if(c<bc || (c==bc && (RND&7)==0)){ bc=c; bp=p; }
            }
            for(int i=m;i>bp;i--) cur[i]=cur[i-1];
            cur[bp]=t;
        }
        int nc=eval_order(cur,n,max_t,max_wt,last_w);
        int accept=0;
        if(nc<=curc) accept=1;
        else if(Temp>0){
            double r=(double)(RND & 0xffffff)/16777216.0;
            if(r < exp(-(nc-curc)/Temp)) accept=1;
        }
        if(accept) curc=nc;
        else memcpy(cur,prev,sizeof(int)*n);
        if(curc<bestc){ bestc=curc; memcpy(best,cur,sizeof(int)*n); }
    }
    memcpy(out,best,sizeof(int)*n);
    free(cur);free(prev);free(best);free(tmp);free(removed);free(max_t);free(max_wt);free(last_w);
    return bestc;
}

/* Greedy polish: all single insertion and swap moves */
static int polish(int* order, int* out, int rounds) {
    int n=g_n, K=g_K;
    int *cur=malloc(sizeof(int)*n), *cand=malloc(sizeof(int)*n), *best=malloc(sizeof(int)*n);
    int *max_t=malloc(sizeof(int)*K), *max_wt=malloc(sizeof(int)*K), *last_w=malloc(sizeof(int)*K);
    memcpy(cur,order,sizeof(int)*n);
    int curc=eval_order(cur,n,max_t,max_wt,last_w);
    int bestc=curc; memcpy(best,cur,sizeof(int)*n);
    for(int r=0;r<rounds;r++){
        int ba=-1, bb=-1, bt=0, bc=curc;
        for(int a=0;a<n;a++) for(int b=0;b<n;b++){
            if(a==b) continue;
            memcpy(cand,cur,sizeof(int)*n);
            do_insert(cand,a,b);
            int c=eval_order(cand,n,max_t,max_wt,last_w);
            if(c<bc){ bc=c; ba=a; bb=b; bt=1; }
        }
        for(int a=0;a<n;a++) for(int b=a+1;b<n;b++){
            memcpy(cand,cur,sizeof(int)*n);
            int x=cand[a]; cand[a]=cand[b]; cand[b]=x;
            int c=eval_order(cand,n,max_t,max_wt,last_w);
            if(c<bc){ bc=c; ba=a; bb=b; bt=2; }
        }
        if(ba<0) break;
        if(bt==1) do_insert(cur,ba,bb);
        else { int x=cur[ba]; cur[ba]=cur[bb]; cur[bb]=x; }
        curc=bc;
        if(curc<bestc){ bestc=curc; memcpy(best,cur,sizeof(int)*n); }
    }
    memcpy(out,best,sizeof(int)*n);
    free(cur);free(cand);free(best);free(max_t);free(max_wt);free(last_w);
    return bestc;
}

int solve_ctx(double seconds, int seed, int sparse, int* best_out) {
    int n=g_n;
    int *o1=malloc(sizeof(int)*n), *o2=malloc(sizeof(int)*n), *o3=malloc(sizeof(int)*n);
    double s0=now_sec();
    int bestc=0x7fffffff;
    memcpy(best_out,o1,0);
    int dummy=0; (void)dummy;
    double t_ig, t_la;
    if(sparse){ t_ig=seconds*0.72; t_la=seconds*0.28; }
    else { t_la=seconds*0.80; t_ig=seconds*0.20; }
    int dmin,dmax,L;
    if(sparse){ dmin=n/5; if(dmin<2) dmin=2; dmax=n/2; if(dmax<dmin+1) dmax=dmin+1; L=n/2; if(L<50) L=50; if(L>500) L=500; }
    else { dmin=2; dmax=n/10; if(dmax<3) dmax=3; L=5*n; if(L<50) L=50; if(L>800) L=800; }
    int c;
    c=run_lahc(t_la, seed+17, L, 65,25,10,0, o1);
    if(c<bestc){ bestc=c; memcpy(best_out,o1,sizeof(int)*n); }
    double rem=seconds-(now_sec()-s0);
    if(rem<0.05) rem=0.05;
    c=run_ig(rem, seed+101, dmin, dmax, 0.5, o2);
    if(c<bestc){ bestc=c; memcpy(best_out,o2,sizeof(int)*n); }
    c=polish(best_out, o3, 2);
    if(c<bestc){ bestc=c; memcpy(best_out,o3,sizeof(int)*n); }
    free(o1);free(o2);free(o3);
    return bestc;
}
"""

_LIB = None
_LIB_TRIED = False
_STATE = {"start": None, "calls": 0, "total": 45.0,
          "worst": 0, "worst_best": None}


def _load_lib():
    global _LIB, _LIB_TRIED
    if _LIB_TRIED:
        return _LIB
    _LIB_TRIED = True
    try:
        td = tempfile.mkdtemp(prefix="sched_")
        cpath = os.path.join(td, "s.c")
        spath = os.path.join(td, "s.so")
        with open(cpath, "w") as f:
            f.write(_C_SRC)
        subprocess.run(["gcc", "-O3", "-shared", "-fPIC", "-o", spath, cpath, "-lm"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
        if os.path.exists(spath):
            lib = ctypes.CDLL(spath)
            lib.init_ctx.argtypes = [ctypes.c_int, ctypes.c_int,
                                     ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                     ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
                                     ctypes.POINTER(ctypes.c_int)]
            lib.solve_ctx.argtypes = [ctypes.c_double, ctypes.c_int, ctypes.c_int,
                                      ctypes.POINTER(ctypes.c_int)]
            lib.solve_ctx.restype = ctypes.c_int
            _LIB = lib
    except Exception:
        _LIB = None
    return _LIB


def _prep(workload):
    txns = workload.txns
    n = len(txns)
    kt = {}
    for i, t in enumerate(txns):
        for op, k, pos, ln in t:
            s = kt.get(k)
            if s is None:
                kt[k] = {i}
            else:
                s.add(i)
    dup = [k for k, s in kt.items() if len(s) >= 2]
    key_id = {k: i for i, k in enumerate(dup)}
    K = len(dup)
    lens = []
    off = [0]
    isw = []
    keys = []
    poss = []
    ops_total = 0
    for t in txns:
        ln = t[0][3] if t else 0
        lens.append(ln)
        for isw_op, k, pos, _ in t:
            kid = key_id.get(k)
            if kid is not None:
                isw.append(1 if isw_op == 'w' else 0)
                keys.append(kid)
                poss.append(pos)
                ops_total += 1
        off.append(ops_total)
    return n, K, lens, off, isw, keys, poss


def _py_eval(pt, order):
    max_t = {}
    max_wt = {}
    last_w = {}
    total = 0
    for tid in order:
        ln, ops = pt[tid]
        start = 1
        for isw, k, pos in ops:
            mt = max_t.get(k)
            if mt is not None:
                if last_w[k] or isw:
                    v = mt + 2 - pos
                else:
                    mw = max_wt.get(k)
                    v = mw + 2 - pos if mw is not None else 1 - pos
                if v > start:
                    start = v
        end = start + ln - 1
        if end > total:
            total = end
        for isw, k, pos in ops:
            t = start + pos - 1
            mt = max_t.get(k)
            if mt is None or t >= mt:
                max_t[k] = t
                last_w[k] = isw
            if isw:
                mw = max_wt.get(k)
                if mw is None or t > mw:
                    max_wt[k] = t
    return total


def _py_search(pt, n, sparse, seconds, seed):
    import random
    import math
    rng = random.Random(seed)
    cur = list(range(n))
    rng.shuffle(cur)
    curc = _py_eval(pt, cur)
    best = curc
    besto = cur[:]
    if sparse:
        dmin = max(2, n // 5)
        dmax = max(dmin + 1, n // 2)
        L = max(50, min(500, n // 2))
    else:
        dmin = 2
        dmax = max(3, n // 10)
        L = max(50, min(800, 5 * n))
    t0 = time.monotonic()
    # alternate LAHC and IG based on sparse
    hist = [curc] * L
    idx = 0
    it = 0
    while time.monotonic() - t0 < seconds:
        it += 1
        if it % 20 == 0:
            # occasionally do an IG step
            d = rng.randint(dmin, min(dmax, n - 1))
            pos = list(range(n))
            rng.shuffle(pos)
            removed = [cur[p] for p in pos[:d]]
            dset = set(removed)
            work = [x for x in cur if x not in dset]
            for t in removed:
                m = len(work)
                bp = 0
                bc = 10 ** 18
                for p in range(m + 1):
                    cand = work[:p] + [t] + work[p:]
                    c = _py_eval(pt, cand)
                    if c < bc:
                        bc = c
                        bp = p
                work.insert(bp, t)
            nc = _py_eval(pt, work)
            if nc <= curc or (nc <= hist[idx]):
                cur = work
                curc = nc
                if nc < best:
                    best = nc
                    besto = cur[:]
            idx = (idx + 1) % L
            hist[idx] = min(hist[idx], curc)
            continue
        cand = cur[:]
        a = rng.randrange(n)
        b = rng.randrange(n)
        if a == b:
            continue
        r = rng.random()
        if r < 0.65:
            x = cand.pop(a)
            cand.insert(b, x)
        elif r < 0.9:
            cand[a], cand[b] = cand[b], cand[a]
        else:
            ln = rng.randint(2, 5)
            ln = min(ln, n)
            aa = rng.randrange(n - ln + 1)
            cand[aa:aa + ln] = cand[aa:aa + ln][::-1]
        c = _py_eval(pt, cand)
        if c <= hist[idx] or c <= curc:
            cur = cand
            curc = c
            if c < best:
                best = c
                besto = cur[:]
        if curc < hist[idx]:
            hist[idx] = curc
        idx = (idx + 1) % L
    return best, besto


def get_best_schedule(workload, num_seqs):
    """
    Get optimal schedule using mixed LAHC / iterated-greedy search.

    Returns:
        Tuple of (lowest makespan, corresponding schedule)
    """
    now = time.monotonic()
    if _STATE["start"] is None:
        _STATE["start"] = now
        _STATE["calls"] = 0
    _STATE["calls"] += 1
    call = _STATE["calls"]
    remaining = max(0.5, _STATE["total"] - (now - _STATE["start"]))
    if call == 1:
        budget = remaining * 0.60
    elif call == 2:
        budget = remaining * 0.45
    else:
        budget = max(0.5, remaining - 0.4)

    n, K, lens, off, isw, keys, poss = _prep(workload)
    dense = (len(isw) > 4 * n)
    sparse = 0 if dense else 1

    lib = _load_lib()
    best_order = None
    best_cost = None
    if lib is not None and n > 0:
        try:
            A = lambda arr: (ctypes.c_int * len(arr))(*arr)
            lib.init_ctx(n, K, A(lens), A(off), A(isw), A(keys), A(poss))
            out = (ctypes.c_int * n)()
            seed = int(time.time() * 1000) % 1000000 + call * 7919
            best_cost = lib.solve_ctx(float(budget), int(seed), int(sparse), out)
            best_order = [int(out[i]) for i in range(n)]
        except Exception:
            best_order = None
            best_cost = None

    if best_order is None:
        pt = []
        for tid in range(n):
            b, e = off[tid], off[tid + 1]
            ops = [(isw[j], keys[j], poss[j]) for j in range(b, e)]
            pt.append((lens[tid], ops))
        seed = int(time.time() * 1000) % 1000000 + call * 7919
        best_cost, best_order = _py_search(pt, n, sparse, budget, seed)

    if best_order is None:
        best_order = list(range(n))
        best_cost = 0
    return best_cost, best_order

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
