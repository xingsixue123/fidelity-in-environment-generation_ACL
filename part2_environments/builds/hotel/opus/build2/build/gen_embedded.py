"""Regenerates the embedded data section at the end of env.py from the spec."""
import json, os, pprint, sys
SPEC = sys.argv[1] if len(sys.argv) > 1 else "../spec"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = "# embedded data (generated from the specification; see build/gen_embedded.py)\n# --------------------------------------------------------------------------\n"
idx = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
tools = json.load(open(os.path.join(SPEC, "tools.json")))
files = {k: os.path.basename(v) for k, v in idx.items()}
def strip(x):
    if isinstance(x, dict):
        return {k: strip(v) for k, v in x.items() if k != "description"}
    if isinstance(x, list):
        return [strip(v) for v in x]
    return x
schemas = {t["function"]["name"]: strip(t["function"]["parameters"]) for t in tools}
p = os.path.join(HERE, "env.py")
src = open(p).read()
head = src[: src.index(MARK) + len(MARK)]
body = "\nTASK_STATE_FILES = " + pprint.pformat(files, width=100, sort_dicts=False) + "\n\n"
body += "TOOL_SCHEMAS = " + pprint.pformat(schemas, width=100, sort_dicts=False) + "\n"
open(p, "w").write(head + body)
print(len(files), len(schemas))
