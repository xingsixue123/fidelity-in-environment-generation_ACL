"""Regenerate the data blocks embedded in env.py and verifier.py from the spec.

Run:  python3 tools/build_embedded.py [SPEC_DIR]
(The delivered env.py / verifier.py do not read the spec at run time.)
"""
import json
import os
import pprint
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = sys.argv[1] if len(sys.argv) > 1 else (
    "<data>/spec")

BEGIN = "# --- BEGIN GENERATED ---"
END = "# --- END GENERATED ---"


def replace_block(path, body):
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    i, j = src.index(BEGIN), src.index(END)
    src = src[: i + len(BEGIN)] + "\n" + body.rstrip() + "\n" + src[j:]
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)


def target_sop(instructions, action):
    s = instructions.split("### Actions with Constraints:")[1].split("### Internal Verification Functions:")[0]
    parts = re.split(r"\n\* (\w+):\n", "\n" + s)
    secs = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}
    return secs.get(action, "")


def main():
    idx = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
    tools = json.load(open(os.path.join(SPEC, "tools.json")))
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))

    schemas = {t["function"]["name"]: t["function"]["parameters"] for t in tools}
    env_body = (
        "TASK_STATE_FILES: dict = " + pprint.pformat(idx, width=110, sort_dicts=False) + "\n\n"
        "TOOL_SCHEMAS: dict = " + pprint.pformat(schemas, width=110, sort_dicts=False) + "\n"
    )
    replace_block(os.path.join(HERE, "env.py"), env_body)

    vt = {}
    for t in tasks:
        action = t["task_id"].split(":")[0]
        vt[t["task_id"]] = {
            "action": action,
            "args": t["user_known_information"],
            "sop": target_sop(t["assistant_instructions"], action),
        }
    ver_body = "TASKS: dict = " + pprint.pformat(vt, width=110, sort_dicts=False) + "\n"
    replace_block(os.path.join(HERE, "verifier.py"), ver_body)
    print("embedded", len(idx), "task files,", len(schemas), "schemas,", len(vt), "tasks")


if __name__ == "__main__":
    main()
