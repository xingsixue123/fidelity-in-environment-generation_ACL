"""Replay the reference solutions through env.py and grade them with verifier.py (all must PASS)."""
import glob, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import env, verifier as V

REF = "<data>/correct_answers"


def describe(outs):
    desc = []
    for o in outs:
        s = []
        for tb in V.SPEC:
            if o.dels[tb]: s.append(f"del {tb[:3]} {sorted(o.dels[tb])}")
            if o.upds[tb]: s.append(f"upd {tb[:3]} " + str({k: {kk: str(vv) for kk, vv in u.items()} for k, u in sorted(o.upds[tb].items())}))
            if o.creates[tb]: s.append(f"new {tb[:3]} x{len(o.creates[tb])}")
        desc.append("; ".join(s) or "NO-CHANGE")
    return " || ".join(desc)


def main(verbose=True):
    E = env.Env(); bad = 0; worst = 0
    for f in sorted(glob.glob(REF + "/*/*.json")):
        d = json.load(open(f)); tid = d["task_id"]; E.reset(tid); pre = E.state()
        trace = [E.call(c["tool"], c["args"]) for c in d["tool_calls"]]
        post = E.state()
        t = time.time(); v = V.verify(tid, pre, post, trace, d["final_answer"]); el = time.time() - t
        worst = max(worst, el); bad += v != "PASS"
        if verbose or v != "PASS":
            print(f"{v:4} {el*1000:5.0f}ms {tid:36} {describe(V.expected_outcomes(tid, pre)[1])}")
    print(f"reference failures: {bad}; slowest verify: {worst*1000:.0f} ms")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main("-q" not in sys.argv) else 0)
