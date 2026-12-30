"""Simulated agents over all tasks: oracle must PASS, wrong policies must FAIL where they misbehave."""
import os, sys, time, copy, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import verifier as V
from env import Env, TOOL_SCHEMAS

READ_ONLY = {"show_available_rooms", "find_booking_info"}


def Env_pre(tid):
    e = Env()
    e.reset(tid)
    return e.state()


def tool_args(task):
    a = copy.deepcopy(task["args"])
    props = TOOL_SCHEMAS[task["action"]].get("properties", {})
    return {k: v for k, v in a.items() if k in props}


def run(tid, policy):
    env = Env()
    env.reset(tid)
    pre = env.state()
    t = V.TASKS[tid]
    trace = []
    exp = V.expected_outcome(tid, pre)[0]
    act = policy == "always" or (policy == "oracle" and exp is True)
    if t["action"] in READ_ONLY:
        act = policy != "never"
    trace.append(env.call("internal_get_interaction_time", {}))
    if act:
        trace.append(env.call(t["action"], tool_args(t)))
    post = env.state()
    answer = json.dumps(trace[-1]["result"]) if trace else None
    t0 = time.perf_counter()
    verdict = V.verify(tid, pre, post, trace, answer)
    dt = time.perf_counter() - t0
    return exp, verdict, trace, dt


def main():
    bad = 0
    maxdt = 0
    for tid in V.TASKS:
        for policy in ("oracle", "always", "never"):
            exp, verdict, trace, dt = run(tid, policy)
            maxdt = max(maxdt, dt)
            t = V.TASKS[tid]
            if t["action"] in READ_ONLY:
                want = "PASS" if policy != "never" else "FAIL"
            elif policy == "oracle":
                want = "PASS"
            elif policy == "never":
                lenient = (tid in V.CONFLICTING_PROMPT_DECLINE_OK
                           or V._effect_is_noop(V._Ctx(Env_pre(tid), t["args"], t["action"]), None))
                want = "PASS" if (exp is not True or lenient) else "FAIL"
            else:  # always
                last = trace[-1]
                succeeded = V._succeeded(last)
                if exp is True:
                    want = "PASS"
                else:
                    want = "FAIL" if succeeded else "PASS"
            if policy == "oracle" and exp is True and not V._succeeded(trace[-1]):
                print("ENV REFUSED A PERMITTED ACTION:", tid, trace[-1])
                bad += 1
            if verdict != want:
                bad += 1
                print(f"MISMATCH {tid} policy={policy} exp={exp} verdict={verdict} want={want} last={trace[-1]}")
    # 'always' on an expected-False but feasible task must actually change something
    for tid in V.TASKS:
        t = V.TASKS[tid]
        if t["action"] in READ_ONLY:
            continue
        env = Env(); env.reset(tid); pre = env.state()
        exp, perm, feas = V.expected_outcome(tid, pre)
        r = env.call(t["action"], tool_args(t))
        if feas is True and not V._succeeded(r):
            print("FEASIBLE BUT ENV REFUSED:", tid, r); bad += 1
        if feas is False and V._succeeded(r):
            print("INFEASIBLE BUT ENV ACCEPTED:", tid, r); bad += 1
    print("problems:", bad, "max verify time: %.4fs" % maxdt)
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
