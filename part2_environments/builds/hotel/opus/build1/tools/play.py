"""Tiny CLI to play an episode by hand (used for manual validation).

  python3 tools/play.py start SESSION TASK_ID      -> prints system prompt + user message
  python3 tools/play.py tools                       -> prints the tool list (name: description + params)
  python3 tools/play.py call SESSION TOOL 'JSON'    -> runs one tool call, prints the trace entry
  python3 tools/play.py end SESSION 'final answer'  -> records the final answer
  python3 tools/play.py grade SESSION               -> prints the verifier verdict
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import env as E  # noqa: E402

SPEC = os.path.join(os.path.dirname(HERE), "spec")
DIR = os.environ.get("PLAY_DIR", "/tmp/hotel_play")


def path(s):
    return os.path.join(DIR, s + ".json")


def main():
    os.makedirs(DIR, exist_ok=True)
    cmd = sys.argv[1]
    if cmd == "tools":
        for name, sch in E.TOOL_SCHEMAS.items():
            print(f"- {name}({', '.join(sch.get('properties', {}))})")
        return
    sess = sys.argv[2]
    if cmd == "start":
        tid = sys.argv[3]
        tasks = {t["task_id"]: t for t in json.load(open(os.path.join(SPEC, "tasks.json")))}
        t = tasks[tid]
        env = E.Env()
        env.reset(tid)
        json.dump({"task_id": tid, "pre": env.state(), "state": env.state(), "trace": [], "answer": None},
                  open(path(sess), "w"))
        print("=== SYSTEM PROMPT ===")
        print(t["assistant_instructions"])
        print("=== USER ===")
        print(t["user_prompt"] + "\n\nKnown information: " + json.dumps(t["user_known_information"]))
        return
    d = json.load(open(path(sess)))
    if cmd == "call":
        env = E.Env()
        env.load_state(d["state"])
        out = env.call(sys.argv[3], json.loads(sys.argv[4]) if len(sys.argv) > 4 else {})
        d["state"] = env.state()
        d["trace"].append(out)
        print(json.dumps(out["result"] if out["ok"] else {"error": out["error"]}))
    elif cmd == "end":
        d["answer"] = sys.argv[3]
        print("recorded")
    elif cmd == "grade":
        import verifier as V
        print(V.verify(d["task_id"], d["pre"], d["state"], d["trace"], d["answer"]))
        return
    json.dump(d, open(path(sess), "w"))


if __name__ == "__main__":
    main()
