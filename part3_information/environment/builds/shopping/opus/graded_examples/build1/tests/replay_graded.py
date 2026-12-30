"""Fidelity + agreement test against the graded examples of the spec:
 1. replays every recorded trace through env.py from the example's pre-state and
    compares each tool result and the final state with the recorded ones
    (order ids, which the reference draws randomly, are normalised);
 2. checks verifier.verify against every reference verdict.
Run: python3 tests/replay_graded.py [path/to/graded_examples.jsonl]"""
import json, os, re, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import env as E
import verifier as V

DEFAULT = ("<data>/"
           "graded_examples.jsonl")
norm = lambda x: json.loads(re.sub(r"ORDER-\d{6}", "ORDER-X", json.dumps(x, sort_keys=True)))


def main(path):
    rows = [json.loads(l) for l in open(path)]
    res_bad = state_bad = ver_bad = 0
    slowest = 0.0
    for r in rows:
        if r["trace"]:
            e = E.Env(); e.load_state(r["pre"])
            for t in r["trace"]:
                out = e.call(t["tool"], t["args"])
                if norm([out["ok"], out["result"], out["error"]]) != norm([t["ok"], t["result"], t["error"]]):
                    res_bad += 1; print("result mismatch", r["example_id"], t["tool"])
            # constructed (tampered) examples legitimately differ from a replay
            if norm(e.state()) != norm(r["post"]) and r["reference_verdict"] == "PASS":
                state_bad += 1; print("state mismatch", r["example_id"])
        t0 = time.time()
        v = V.verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
        slowest = max(slowest, time.time() - t0)
        if v != r["reference_verdict"]:
            ver_bad += 1; print("verdict mismatch", r["example_id"], r["task_id"], v, r["reference_verdict"])
    print(f"examples={len(rows)} result_mismatches={res_bad} state_mismatches={state_bad} "
          f"verdict_mismatches={ver_bad} slowest_verify={slowest*1000:.1f}ms")
    return 0 if not (res_bad or state_bad or ver_bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else DEFAULT))
