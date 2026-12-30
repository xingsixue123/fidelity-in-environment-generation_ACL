import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START

import time as _time
import math as _math

_BUDGETS = {0: 37.0, 1: 3.0, 2: 9.0}
_TEMPS = {0: 2.0, 1: 2.0, 2: 1.0}
_CALLS = [0]


def _prep(workload):
    from collections import defaultdict
    tx = defaultdict(set)
    nw = defaultdict(int)
    for i, t in enumerate(workload.txns):
        for (o, k, p, l) in t:
            tx[k].add(i)
            if o == "w":
                nw[k] += 1
    keyid = {}
    WR, RD, LENS = [], [], []
    for t in workload.txns:
        L = 0
        wr, rd = [], []
        for (o, k, p, l) in t:
            L = l
            if len(tx[k]) > 1 and nw[k] > 0:
                if k not in keyid:
                    keyid[k] = len(keyid)
                if o == "w":
                    wr.append((keyid[k], 2 - p, p - 1))
                else:
                    rd.append((keyid[k], 2 - p, p - 1))
        WR.append(tuple(wr))
        RD.append(tuple(rd))
        LENS.append(L)
    return WR, RD, LENS, max(1, len(keyid))


def _run(WR, RD, LENS, seq, a, LW, MT, ms, sm, alpha, thr, snaps):
    LW = LW[:]
    MT = MT[:]
    n = len(seq)
    for idx in range(a, n):
        if snaps is not None:
            snaps[idx] = (LW[:], MT[:], ms, sm)
        x = seq[idx]
        wr = WR[x]
        rd = RD[x]
        s = 1
        for (k, c, d) in wr:
            v = MT[k] + c
            if v > s:
                s = v
        for (k, c, d) in rd:
            v = LW[k] + c
            if v > s:
                s = v
        for (k, c, d) in wr:
            LW[k] = MT[k] = s + d
        for (k, c, d) in rd:
            tt = s + d
            if tt > MT[k]:
                MT[k] = tt
        e = s + LENS[x] - 1
        sm += e
        if e > ms:
            ms = e
        if ms + alpha * sm > thr:
            return ms + alpha * sm, ms
    return ms + alpha * sm, ms


def _greedy(WR, RD, LENS, nk, rng, crit, noise):
    n = len(WR)
    rem = list(range(n))
    seq = []
    LW = [-1] * nk
    MT = [-10 ** 9] * nk
    ms = 0
    while rem:
        bk = None
        best = None
        for x in rem:
            s = 1
            for (k, c, d) in WR[x]:
                v = MT[k] + c
                if v > s:
                    s = v
            for (k, c, d) in RD[x]:
                v = LW[k] + c
                if v > s:
                    s = v
            e = s + LENS[x] - 1
            if crit == 0:
                key = (max(ms, e), rng.random())
            elif crit == 1:
                key = (s + noise * rng.random(), -LENS[x])
            else:
                key = (max(ms, e), s + noise * rng.random())
            if bk is None or key < bk:
                bk = key
                best = x
        x = best
        s = 1
        for (k, c, d) in WR[x]:
            v = MT[k] + c
            if v > s:
                s = v
        for (k, c, d) in RD[x]:
            v = LW[k] + c
            if v > s:
                s = v
        for (k, c, d) in WR[x]:
            LW[k] = MT[k] = s + d
        for (k, c, d) in RD[x]:
            tt = s + d
            if tt > MT[k]:
                MT[k] = tt
        e = s + LENS[x] - 1
        if e > ms:
            ms = e
        seq.append(x)
        rem.remove(x)
    return ms, seq


def _anneal(WR, RD, LENS, nk, seq, T0, T1, tl, rng, alpha):
    n = len(seq)
    snaps = [None] * n
    LW0 = [-1] * nk
    MT0 = [-10 ** 9] * nk
    cur, cms = _run(WR, RD, LENS, seq, 0, LW0, MT0, 0, 0, alpha, 1e18, snaps)
    best = cms
    bs = seq[:]
    rnd = rng.random
    rr = rng.randrange
    log = _math.log
    t0 = _time.time()
    it = 0
    T = T0
    while True:
        if it & 63 == 0:
            el = (_time.time() - t0) / tl
            if el >= 1:
                break
            T = T0 * (T1 / T0) ** el
        it += 1
        i = rr(n)
        j = rr(n)
        if i == j:
            continue
        s2 = seq[:]
        if rnd() < 0.8:
            x = s2.pop(i)
            s2.insert(j, x)
        else:
            s2[i], s2[j] = s2[j], s2[i]
        a = i if i < j else j
        thr = cur - T * log(rnd() + 1e-300)
        LW, MT, ms, sm = snaps[a]
        c, cm = _run(WR, RD, LENS, s2, a, LW, MT, ms, sm, alpha, thr, None)
        if c <= thr:
            seq = s2
            cur = c
            _run(WR, RD, LENS, seq, a, LW, MT, ms, sm, alpha, 1e18, snaps)
            if cm < best:
                best = cm
                bs = s2[:]
    return best, bs



def _chain(WR, RD, LENS, nk, seed, tl, T0, T1, alpha):
    import random as _random
    rng = _random.Random(seed)
    tstart = _time.time()
    best_ms, best_seq = None, None
    for crit, noise in [(1, 0.0), (0, 0.0), (2, 1.0), (1, 1.0)]:
        ms, sq = _greedy(WR, RD, LENS, nk, rng, crit, noise)
        if best_ms is None or ms < best_ms:
            best_ms, best_seq = ms, sq
    remaining = tl - (_time.time() - tstart)
    if remaining > 0.2:
        ms, sq = _anneal(WR, RD, LENS, nk, best_seq[:], T0, T1, remaining, rng, alpha)
        if ms < best_ms:
            best_ms, best_seq = ms, sq
    return best_ms, best_seq


def _child(conn, args):
    try:
        conn.send(_chain(*args))
    except BaseException:
        pass
    finally:
        try:
            conn.close()
        except BaseException:
            pass
        import os as _os
        _os._exit(0)


def _ncpu():
    import os as _os
    try:
        n = len(_os.sched_getaffinity(0))
    except Exception:
        n = _os.cpu_count() or 1
    return max(1, min(2, n))


_C_SRC = r"""
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <time.h>
static double now(void){struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+t.tv_nsec*1e-9;}
static __thread unsigned long long rs;
static inline unsigned long long xr(void){rs^=rs<<13;rs^=rs>>7;rs^=rs<<17;return rs;}
static inline double ur(void){return (xr()>>11)*(1.0/9007199254740992.0);}
typedef struct {int n,nk; const int *ws,*wk,*wc,*wd,*rsx,*rk,*rc,*rd,*lens; double alpha;} P;
/* simulate seq from a, starting from snapshot state; optionally store snapshots */
static double runf(const P*p,const int*seq,int a,const int*sLW,const int*sMT,int ms,double sm,double thr,int*outms,int*LW,int*MT,int*snLW,int*snMT,int*snms,double*snsm){
  int nk=p->nk,n=p->n;
  memcpy(LW,sLW,nk*sizeof(int));memcpy(MT,sMT,nk*sizeof(int));
  for(int idx=a;idx<n;idx++){
    if(snLW){memcpy(snLW+(size_t)idx*nk,LW,nk*sizeof(int));memcpy(snMT+(size_t)idx*nk,MT,nk*sizeof(int));snms[idx]=ms;snsm[idx]=sm;}
    int x=seq[idx],s=1;
    for(int o=p->ws[x];o<p->ws[x+1];o++){int v=MT[p->wk[o]]+p->wc[o];if(v>s)s=v;}
    for(int o=p->rsx[x];o<p->rsx[x+1];o++){int v=LW[p->rk[o]]+p->rc[o];if(v>s)s=v;}
    for(int o=p->ws[x];o<p->ws[x+1];o++){int k=p->wk[o];LW[k]=MT[k]=s+p->wd[o];}
    for(int o=p->rsx[x];o<p->rsx[x+1];o++){int k=p->rk[o];int tt=s+p->rd[o];if(tt>MT[k])MT[k]=tt;}
    int e=s+p->lens[x]-1; sm+=e; if(e>ms)ms=e;
    if(ms+p->alpha*sm>thr){*outms=ms;return ms+p->alpha*sm;}
  }
  *outms=ms;return ms+p->alpha*sm;
}
int sa(int n,int nk,const int*ws,const int*wk,const int*wc,const int*wd,const int*rsx,const int*rk,const int*rc,const int*rd,const int*lens,
       int*seq,double T0,double T1,double tl,unsigned long long seed,double alpha,double pins){
  P p={n,nk,ws,wk,wc,wd,rsx,rk,rc,rd,lens,alpha};
  rs=seed*2654435761ULL+88172645463325252ULL; if(!rs)rs=1;
  int *snLW=malloc(sizeof(int)*(size_t)n*nk),*snMT=malloc(sizeof(int)*(size_t)n*nk),*snms=malloc(sizeof(int)*n);
  double*snsm=malloc(sizeof(double)*n);
  int *LW=malloc(sizeof(int)*nk),*MT=malloc(sizeof(int)*nk),*L0=malloc(sizeof(int)*nk),*M0=malloc(sizeof(int)*nk);
  int *s2=malloc(sizeof(int)*n),*best=malloc(sizeof(int)*n);
  for(int k=0;k<nk;k++){L0[k]=-1;M0[k]=-1000000000;}
  int cms; double cur=runf(&p,seq,0,L0,M0,0,0,1e300,&cms,LW,MT,snLW,snMT,snms,snsm);
  int bms=cms; memcpy(best,seq,sizeof(int)*n);
  double t0=now(),T=T0; long it=0;
  for(;;){
    if((it&255)==0){double el=(now()-t0)/tl; if(el>=1)break; T=T0*pow(T1/T0,el);}
    it++;
    int i=xr()%n,j=xr()%n; if(i==j)continue;
    memcpy(s2,seq,sizeof(int)*n);
    if(ur()<pins){int x=s2[i]; if(i<j)memmove(s2+i,s2+i+1,sizeof(int)*(j-i)); else memmove(s2+j+1,s2+j,sizeof(int)*(i-j)); s2[j]=x;}
    else {int t=s2[i];s2[i]=s2[j];s2[j]=t;}
    int a=i<j?i:j;
    double thr=cur-T*log(ur()+1e-300);
    int m; double c=runf(&p,s2,a,snLW+(size_t)a*nk,snMT+(size_t)a*nk,snms[a],snsm[a],thr,&m,LW,MT,0,0,0,0);
    if(c<=thr){
      memcpy(seq,s2,sizeof(int)*n); cur=c;
      int m2; memcpy(L0,snLW+(size_t)a*nk,nk*sizeof(int));memcpy(M0,snMT+(size_t)a*nk,nk*sizeof(int));
      runf(&p,seq,a,L0,M0,snms[a],snsm[a],1e300,&m2,LW,MT,snLW,snMT,snms,snsm);
      if(m<bms){bms=m;memcpy(best,seq,sizeof(int)*n);}
    }
  }
  memcpy(seq,best,sizeof(int)*n);
  free(snLW);free(snMT);free(snms);free(snsm);free(LW);free(MT);free(L0);free(M0);free(s2);free(best);
  return bms;
}
"""

_LIB = [None]


def _get_lib():
    if _LIB[0] is not None:
        return _LIB[0]
    _LIB[0] = False
    try:
        import ctypes, os, subprocess, tempfile
        d = tempfile.mkdtemp(prefix="txnsa_")
        src = os.path.join(d, "sa.c")
        so = os.path.join(d, "sa.so")
        with open(src, "w") as f:
            f.write(_C_SRC)
        for cc in ("cc", "gcc", "clang"):
            try:
                r = subprocess.run([cc, "-O2", "-shared", "-fPIC", "-o", so, src, "-lm"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                if r.returncode == 0 and os.path.exists(so):
                    break
            except Exception:
                continue
        if not os.path.exists(so):
            return False
        lib = ctypes.CDLL(so)
        P = ctypes.POINTER(ctypes.c_int)
        lib.sa.restype = ctypes.c_int
        lib.sa.argtypes = [ctypes.c_int, ctypes.c_int] + [P] * 10 + [
            ctypes.c_double, ctypes.c_double, ctypes.c_double, ctypes.c_ulonglong,
            ctypes.c_double, ctypes.c_double]
        _LIB[0] = lib
    except Exception:
        _LIB[0] = False
    return _LIB[0]


def _c_schedule(lib, WR, RD, LENS, nk, call, budget, T0, T1, alpha, nthreads):
    import ctypes, random as _random, threading
    n = len(WR)
    ws, wk, wc, wd, rsx, rk, rc, rd = [0], [], [], [], [0], [], [], []
    for x in range(n):
        for (k, c, d) in WR[x]:
            wk.append(k); wc.append(c); wd.append(d)
        ws.append(len(wk))
        for (k, c, d) in RD[x]:
            rk.append(k); rc.append(c); rd.append(d)
        rsx.append(len(rk))

    def arr(l):
        return (ctypes.c_int * max(1, len(l)))(*l)

    A = [arr(ws), arr(wk), arr(wc), arr(wd), arr(rsx), arr(rk), arr(rc), arr(rd), arr(LENS)]
    t0 = _time.time()
    rng = _random.Random(777 + call)
    _, g = _greedy(WR, RD, LENS, nk, rng, 1, 0.0)
    tl = max(0.2, budget - (_time.time() - t0))
    results = [None] * nthreads

    def work(t):
        sq = arr(g)
        ms = lib.sa(n, nk, *A, sq, T0, T1, tl, 1000003 * (call + 1) + 7919 * t + 1, alpha, 0.8)
        results[t] = (ms, list(sq))

    ths = [threading.Thread(target=work, args=(t,)) for t in range(1, nthreads)]
    for th in ths:
        th.start()
    work(0)
    for th in ths:
        th.join()
    best = None
    for r in results:
        if r is None:
            continue
        ms, sq = r
        if len(sq) == n and sorted(sq) == list(range(n)):
            if best is None or ms < best[0]:
                best = (ms, sq)
    return best[1] if best else None


def get_best_schedule(workload, num_seqs):
    """
    Simulated annealing over transaction orders (insert/swap moves) using an
    exact incremental re-implementation of the makespan simulator. Uses a
    compiled C kernel when a C compiler is available, else pure Python.
    """
    call = _CALLS[0]
    _CALLS[0] += 1
    t0 = _time.time()
    budget = _BUDGETS.get(call, 5.0)
    seq = None
    try:
        lib = _get_lib()
        if lib:
            WR, RD, LENS, nk = _prep(workload)
            if len(WR) > 1:
                seq = _c_schedule(lib, WR, RD, LENS, nk, call, budget - (_time.time() - t0),
                                  _TEMPS.get(call, 2.0), 0.05, 0.004, 2)
    except Exception:
        seq = None
    if seq is None:
        _BUDGETS[call] = max(0.5, budget - (_time.time() - t0))
        seq = _py_schedule(workload, call)
    return workload.get_opt_seq_cost(seq), seq

def _py_schedule(workload, call):
    """
    Greedy construction followed by simulated annealing (insert/swap moves)
    using an exact, incremental re-implementation of the makespan simulator.
    Several independent annealing chains run in parallel (forked processes)
    when multiple CPUs are available; the best schedule is returned.
    """
    budget = _BUDGETS.get(call, 5.0)
    WR, RD, LENS, nk = _prep(workload)
    n = len(WR)
    if n <= 1:
        return list(range(n))
    T0, T1, alpha = _TEMPS.get(call, 2.0), 0.05, 0.02
    k = _ncpu()
    procs = []
    if k > 1:
        try:
            import multiprocessing as _mp
            ctx = _mp.get_context("fork")
            for c in range(1, k):
                r, w = ctx.Pipe(False)
                p = ctx.Process(target=_child, args=(w, (WR, RD, LENS, nk, 1000 * call + c, budget, T0, T1, alpha)))
                p.daemon = True
                p.start()
                w.close()
                procs.append((p, r))
        except Exception:
            pass
    tstart = _time.time()
    best_ms, best_seq = _chain(WR, RD, LENS, nk, 1000 * call, budget, T0, T1, alpha)
    for p, r in procs:
        try:
            left = max(0.05, budget + 2.0 - (_time.time() - tstart))
            if r.poll(left):
                ms, sq = r.recv()
                if len(sq) == n and len(set(sq)) == n and ms < best_ms:
                    best_ms, best_seq = ms, sq
        except Exception:
            pass
        try:
            p.join(0.2)
            if p.is_alive():
                p.terminate()
        except Exception:
            pass
    return best_seq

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
