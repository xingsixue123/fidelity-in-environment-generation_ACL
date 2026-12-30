"""Regenerate the embedded tables in env.py and verifier.py from the specification.

    python3 tools/build_tables.py
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
from parse_sop import SPEC, load  # noqa: E402


def replace_block(path, begin, end, body):
    src = open(path).read()
    pat = re.compile(re.escape(begin) + r".*?" + re.escape(end), re.S)
    assert pat.search(src), (path, begin)
    src = pat.sub(lambda m: begin + "\n" + body + end, src)
    open(path, "w").write(src)


def main():
    tools = json.load(open(os.path.join(SPEC, "tools.json")))
    schemas = {t["function"]["name"]: t["function"]["parameters"] for t in tools}
    index = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
    t2f = {k: os.path.basename(v) for k, v in index.items()}
    env_body = (
        "TOOL_SCHEMAS = json.loads(r'''" + json.dumps(schemas, sort_keys=True) + "''')\n"
        "TASK_TO_FILE = json.loads(r'''" + json.dumps(t2f, sort_keys=True) + "''')\n"
    )
    replace_block(os.path.join(HERE, "env.py"), "# --- BEGIN GENERATED ENV TABLES ---",
                  "# --- END GENERATED ENV TABLES ---", env_body)
    table = load()
    blob = json.dumps(table, sort_keys=True, ensure_ascii=True)
    assert "'''" not in blob
    ver_body = "_TASKS = json.loads(r'''" + blob + "''')\n"
    replace_block(os.path.join(HERE, "verifier.py"), "# --- BEGIN GENERATED TASK TABLE ---",
                  "# --- END GENERATED TASK TABLE ---", ver_body)
    print("ok", len(schemas), len(t2f), len(table))


if __name__ == "__main__":
    main()
