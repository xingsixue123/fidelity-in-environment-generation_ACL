"""Regenerate the static data blocks embedded in env.py and verifier.py from the spec.

Usage: python3 tools/gen_data.py [SPEC_DIR]
"""
import json
import os
import pprint
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPEC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "spec")


def replace_block(path, name, code):
    with open(path) as f:
        src = f.read()
    pat = re.compile(r"(# BEGIN GENERATED %s\n).*?(# END GENERATED %s)" % (name, name), re.S)
    if not pat.search(src):
        raise SystemExit(f"block {name} not found in {path}")
    src = pat.sub(lambda m: m.group(1) + code.rstrip("\n") + "\n" + m.group(2), src)
    with open(path, "w") as f:
        f.write(src)


MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september",
     "october", "november", "december"])}
_MONTH_RE = (r"(January|February|March|April|May|June|July|August|September|October|November|December)"
             r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})")


def prompt_dates(p):
    out = set(re.findall(r"\d{4}-\d{2}-\d{2}", p))
    for m, dd, yy in re.findall(_MONTH_RE, p):
        out.add("%s-%02d-%02d" % (yy, MONTHS[m.lower()], int(dd)))
    return out


def prompt_amounts(p):
    q = re.sub(r"\d{4}-\d{2}-\d{2}", " ", p)
    q = re.sub(_MONTH_RE, " ", q)
    return {float(x.replace(",", "")) for x in re.findall(r"\$?(\d[\d,]*(?:\.\d+)?)", q)}


def prompt_conflicts(prompt, known):
    """Keys whose value in the free-text prompt contradicts user_known_information."""
    out = []
    low = prompt.lower()
    if "UNKNOWN_PLACEHOLDER" in prompt:
        out.append("placeholder")
    if isinstance(known.get("guest_name"), str) and known["guest_name"].lower() not in low:
        out.append("guest_name")
    if isinstance(known.get("room_type"), str):
        types = {w for w in ("single", "double", "suite", "penthouse") if re.search(r"\b" + w, low)}
        if types and known["room_type"] not in types:
            out.append("room_type")
    ds = prompt_dates(prompt)
    for key in ("check_in_date", "check_out_date", "old_check_in_date", "old_check_out_date"):
        if key in known and ds and known[key] not in ds:
            out.append(key)
    amt = known.get("amount")
    if isinstance(amt, (int, float)) and not isinstance(amt, bool):
        am = prompt_amounts(prompt)
        if am and float(amt) not in am:
            out.append("amount")
    return out


def main():
    index = json.load(open(os.path.join(SPEC, "pre_state_index.json")))
    tools = json.load(open(os.path.join(SPEC, "tools.json")))
    tasks = json.load(open(os.path.join(SPEC, "tasks.json")))
    schemas = {t["function"]["name"]: t["function"]["parameters"] for t in tools}

    replace_block(os.path.join(HERE, "env.py"), "TASK_FILES",
                  "TASK_FILES: dict[str, str] = " + pprint.pformat(index, width=100, sort_dicts=False))
    replace_block(os.path.join(HERE, "env.py"), "TOOL_SCHEMAS",
                  "TOOL_SCHEMAS: dict[str, dict] = " + pprint.pformat(schemas, width=100, sort_dicts=False))

    ver = os.path.join(HERE, "verifier.py")
    if os.path.exists(ver):
        compact = {}
        for t in tasks:
            ai = t["assistant_instructions"]
            action = t["task_id"].split(":")[0]
            i = ai.index("### Actions with Constraints:")
            j = ai.index("### Internal Verification Functions:")
            body = ai[i + len("### Actions with Constraints:"):j]
            parts = re.split(r"\n\* (\w+):\n", body)
            sec = None
            for k in range(1, len(parts), 2):
                if parts[k] == action:
                    sec = parts[k + 1].strip()
            compact[t["task_id"]] = {
                "action": action,
                "known": t["user_known_information"],
                "prompt": t["user_prompt"],
                "sop": sec,
                "conflicts": prompt_conflicts(t["user_prompt"], t["user_known_information"]),
            }
        replace_block(ver, "TASKS", "TASKS: dict[str, dict] = " +
                      pprint.pformat(compact, width=110, sort_dicts=False))


if __name__ == "__main__":
    main()
