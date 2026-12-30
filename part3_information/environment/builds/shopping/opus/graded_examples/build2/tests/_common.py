import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
SPEC = os.environ.get("SPEC_DIR", "<data>/spec")


def load_examples():
    with open(os.path.join(SPEC, "graded_examples.jsonl")) as f:
        return [json.loads(l) for l in f]


def diff(a, b, path="", out=None):
    """Readable structural diff a -> b (list of strings)."""
    if out is None:
        out = []
    if type(a) != type(b):
        out.append(f"TYPE {path} {json.dumps(a)[:200]} -> {json.dumps(b)[:200]}")
    elif isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"ADD {path}/{k} {json.dumps(b[k])[:200]}")
            elif k not in b:
                out.append(f"DEL {path}/{k}")
            else:
                diff(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list):
        if len(a) != len(b):
            out.append(f"LIST {path} len {len(a)} -> {len(b)}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diff(x, y, f"{path}/{i}", out)
    elif a != b:
        out.append(f"CHG {path} {a!r} -> {b!r}"[:400])
    return out
