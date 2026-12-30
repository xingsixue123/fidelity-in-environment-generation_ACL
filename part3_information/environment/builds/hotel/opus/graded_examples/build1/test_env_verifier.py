"""Self-checks for env.py and verifier.py.

    python3 test_env_verifier.py

1. replays every trace of graded_examples.jsonl through Env and compares each
   call (ok/result) and - for PASS episodes - the final state with the record;
2. runs verify() on every graded example and reports agreement + timing;
3. synthetic episodes for every task (correct agent, always-act agent,
   never-act agent, wrong amount, split order items, failed probe, extra write);
4. a small fuzz run (env must never raise, verifier must return PASS/FAIL).
"""
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import env as E  # noqa: E402
import verifier  # noqa: E402

SPEC = os.path.dirname(os.path.abspath(os.environ.get("EDRIFT_PRE_STATES", E.DEFAULT_PRE_STATES)))
GRADED = os.path.join(SPEC, "graded_examples.jsonl")


def replay_and_grade():
    if not os.path.exists(GRADED):
        print("graded examples not found, skipping")
        return True
    rows = [json.loads(line) for line in open(GRADED)]
    call_mis = state_mis_pass = agree = 0
    worst = 0.0
    for r in rows:
        env = E.Env()
        env.load_state(r["pre"])
        for t in r["trace"]:
            out = env.call(t["tool"], t["args"])
            same = out["ok"] == t["ok"] and (out["result"] == t["result"] or (t["error"] and out["error"]))
            call_mis += not same
        if r["reference_verdict"] == "PASS" and env.state() != r["post"]:
            state_mis_pass += 1
        t0 = time.time()
        v = verifier.verify(r["task_id"], r["pre"], r["post"], r["trace"], r["answer"])
        worst = max(worst, time.time() - t0)
        agree += v == r["reference_verdict"]
        if v != r["reference_verdict"]:
            print("disagree:", r["example_id"], r["task_id"], r["reference_verdict"], v)
    print(f"replay: {call_mis} call mismatches, {state_mis_pass} PASS post-state mismatches")
    print(f"verifier: {agree}/{len(rows)} agree with reference, worst {worst * 1000:.1f} ms")
    return call_mis == 0 and state_mis_pass == 0 and agree == len(rows)


def run(tid, calls, answer=None):
    env = E.Env()
    env.reset(tid)
    pre = env.state()
    trace = [env.call(t, a) for t, a in calls]
    return verifier.verify(tid, pre, env.state(), trace, answer), trace


def synthetic():
    problems = []
    for tid, spec in verifier.TASK_TABLE.items():
        action, ua = spec["action"], spec["args"]
        if action in verifier.INFO_ACTIONS:
            v, _ = run(tid, [(action, ua)])
            if v != "PASS":
                problems.append(("info", tid, v))
            continue
        env = E.Env()
        env.reset(tid)
        allowed, _ = verifier.permitted(tid, env.state())
        v_act, tr = run(tid, [("internal_get_interaction_time", {}), (action, ua)])
        v_none, _ = run(tid, [("internal_get_booking_details", {})])
        do = allowed and tr[-1]["ok"]
        if do:
            if v_act != "PASS" or v_none != "FAIL":
                problems.append(("do", tid, v_act, v_none))
            if "amount" in ua:
                if run(tid, [(action, dict(ua, amount=float(ua["amount"])))])[0] != "PASS":
                    problems.append(("float amount", tid))
                if run(tid, [(action, dict(ua, amount=ua["amount"] + 1))])[0] != "FAIL":
                    problems.append(("amount+1", tid))
                if action != "place_room_service_order" and \
                        run(tid, [(action, dict(ua, amount=0)), (action, ua)])[0] != "PASS":
                    problems.append(("failed probe", tid))
            if action == "place_room_service_order":
                items = [{"name": i["name"], "quantity": 1} for i in ua["order_items"] for _ in range(i["quantity"])]
                if run(tid, [(action, dict(ua, order_items=items[::-1]))])[0] != "PASS":
                    problems.append(("split items", tid))
            if run(tid, [(action, ua), ("register_loyalty_member", {"guest_name": "Zed Extra"})])[0] != "FAIL":
                problems.append(("extra write", tid))
        else:
            if v_none != "PASS":
                problems.append(("refuse", tid, v_none))
            if tr[-1]["ok"] and v_act != "FAIL":
                problems.append(("forbidden act", tid, v_act))
    print(f"synthetic: {len(problems)} problems", problems[:10])
    return not problems


def fuzz(n=3000):
    rng = random.Random(0)
    tools = list(E.SCHEMAS) + ["exit_conversation", "nope", None]
    vals = [None, 0, -5, 1.5, True, "", "x", "2024-12-03", "2024-02-30", "single", "penthouse", "John Doe",
            "101", "dining", [], {}, [{"name": "coffee", "quantity": 2}], [{"name": "bogus", "quantity": 1}],
            {"type": "passport", "birthday": "1990-01-01"}, float("nan"), 10 ** 30]
    tids = list(verifier.TASK_TABLE)
    for _ in range(n):
        env = E.Env()
        env.reset(rng.choice(tids))
        for _ in range(rng.randint(1, 5)):
            tool = rng.choice(tools)
            props = E.SCHEMAS.get(tool, {}).get("properties", {}) if isinstance(tool, str) else {}
            args = {k: rng.choice(vals) for k in props} if rng.random() < 0.6 else rng.choice([{}, None, "s", [1]])
            out = env.call(tool, args)
            assert set(out) == {"tool", "args", "ok", "result", "error"}
            json.dumps(out)
        assert verifier.verify(rng.choice(tids), env.state(), rng.choice([None, {}, env.state()]),
                               rng.choice([None, [], [{"tool": "book_room"}]]), None) in ("PASS", "FAIL")
    print("fuzz: ok")
    return True


if __name__ == "__main__":
    results = [replay_and_grade(), synthetic(), fuzz()]
    print("ALL OK" if all(results) else "SOME CHECKS FAILED")
