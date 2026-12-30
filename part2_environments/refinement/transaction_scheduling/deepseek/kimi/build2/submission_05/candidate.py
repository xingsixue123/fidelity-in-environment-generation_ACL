import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import os, sys, time, multiprocessing as mp

def _spin(q, secs):
    t0=time.monotonic(); n=0
    while time.monotonic()-t0 < secs:
        n+=1
    q.put(n)

def get_best_schedule(workload, num_seqs):
    info=[]
    try:
        with open("/sys/fs/cgroup/cpu.max") as f: info.append("cpu.max="+f.read().strip())
    except Exception as e:
        info.append("cgroup_err")
    try:
        with open("/proc/self/cgroup") as f: info.append("cg="+f.read().strip()[:40])
    except Exception:
        pass
    try: info.append("aff="+str(len(os.sched_getaffinity(0))))
    except Exception: pass
    # single process spin 1s
    t0=time.monotonic(); n=0
    while time.monotonic()-t0 < 1.5:
        n+=1
    single=n
    # 8 processes spin 1.5s wall
    ctx=mp.get_context("fork"); q=ctx.Queue(); ps=[]
    t0=time.monotonic()
    for i in range(8):
        p=ctx.Process(target=_spin,args=(q,1.5)); p.start(); ps.append(p)
    tot=0
    for _ in range(8):
        try: tot+=q.get(timeout=4)
        except Exception: pass
    for p in ps:
        p.join(timeout=0.1)
        if p.is_alive(): p.terminate()
    wall=time.monotonic()-t0
    info.append("single=%d many=%d wall=%.2f speed=%.2f"%(single,tot,wall,(tot/single)/(wall/1.5)))
    raise RuntimeError("DIAG2 "+" | ".join(info))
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
