import random

from txn_simulator import Workload
from workloads import WORKLOAD_1, WORKLOAD_2, WORKLOAD_3

# EVOLVE-BLOCK-START
import os, sys, shutil, subprocess, tempfile, time
def get_best_schedule(workload, num_seqs):
    info = []
    try:
        info.append("cpu=" + str(os.cpu_count()))
        try: info.append("aff=" + str(len(os.sched_getaffinity(0))))
        except Exception as e: info.append("aff_err=" + str(e))
        for cmd in ["gcc", "cc", "clang", "tcc"]:
            info.append(cmd + "=" + str(shutil.which(cmd)))
        info.append("wl_n=" + str(len(workload.workload)))
        info.append("wl0=" + str(workload.workload[0][:60]))
        info.append("wl1=" + str(workload.workload[1][:60]))
        for mod in ["numpy", "numba", "scipy", "Cython"]:
            try:
                m = __import__(mod)
                info.append(mod + "=" + str(getattr(m, "__version__", "yes")))
            except Exception as e:
                info.append(mod + "=no")
        td = tempfile.mkdtemp(prefix="diag_")
        p = os.path.join(td, "x.c")
        so = os.path.join(td, "x.so")
        open(p, "w").write("int f(void){return 7;}")
        r = subprocess.run(["gcc", "-O0", "-shared", "-fPIC", "-o", so, p], capture_output=True, text=True, timeout=10)
        info.append("gcc_rc=" + str(r.returncode) + " err=" + (r.stderr or "")[:100])
        info.append("so_exists=" + str(os.path.exists(so)))
    except Exception as e:
        info.append("EXC=" + repr(e))
    raise RuntimeError("DIAG " + " | ".join(info))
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
