"""Judge released answers with a reference: python common/judge.py <unit> <answers.jsonl.xz> <verdicts.tsv>

Writes one row per answer: answer_id, PASS / FAIL (the same labels as `reference_verdict` in answers/index.tsv).
"""
import importlib
import json
import lzma
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from common.golden import TraceEntry


def main() -> None:
    unit, answers, out = sys.argv[1:4]
    verify = importlib.import_module(f"units.{unit}.unit").verify
    with lzma.open(answers, "rt", encoding="utf-8") as src, open(out, "w", encoding="utf-8") as dst:
        for line in src:
            a = json.loads(line)
            c = a["content"]
            v = verify(a["task"], c["pre"], c["post"], [TraceEntry(**t) for t in c["trace"]], c["answer"])
            dst.write(f"{a['answer_id']}\t{'PASS' if v.status == 'PASS' else 'FAIL'}\n")


if __name__ == "__main__":
    main()
