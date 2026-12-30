"""Print, per task, each SOP condition's value on the pre-state, feasibility and expected outcome."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V
from env import Env, TASK_STATE_FILES

def leaves(node):
    if node[0] in ("AND", "OR") and len(node) == 2 and isinstance(node[1], list):
        for ch in node[1]:
            yield from leaves(ch)
    else:
        yield node

def main(filt=None):
    env = Env()
    stats = {}
    for tid, t in V.TASKS.items():
        if filt and not tid.startswith(filt):
            continue
        env.reset(tid)
        pre = env.state()
        tree = V.parse_sop(t["sop"])
        ctx = V._Ctx(pre, t["args"], t["action"])
        vals = [(l[0], V._eval(l, ctx)) for l in leaves(tree)]
        unknown = [l for l in leaves(tree) if l[0] == "unknown"]
        exp, perm, feas = V.expected_outcome(tid, pre)
        stats[exp] = stats.get(exp, 0) + 1
        flag = "" if exp is not None else "  <-- AMBIGUOUS"
        print(f"{tid:28s} {TASK_STATE_FILES[tid][-8:-5]} {pre['interaction_time']} exp={exp} perm={perm} feas={feas} "
              + " ".join(f"{k}={'T' if v else ('F' if v is False else '?')}" for k, v in vals) + flag)
        for u in unknown:
            print("   UNKNOWN LEAF:", u)
    print(stats)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
