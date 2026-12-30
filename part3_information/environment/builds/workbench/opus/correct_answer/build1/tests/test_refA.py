"""Replay every reference solution through the env and check the verifier says PASS."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from replay_util import load_refs, replay, HERE
sys.path.insert(0, HERE)
import verifier

def main():
    refs = load_refs()
    bad = 0
    worst = 0.0
    for tid, d in refs.items():
        pre, post, trace = replay(tid, d["tool_calls"])
        t0 = time.perf_counter()
        v = verifier.verify(tid, pre, post, trace, d.get("final_answer"))
        worst = max(worst, time.perf_counter() - t0)
        if v != "PASS":
            bad += 1
            print("NOT PASS:", tid, v)
    print("refA: %d/%d PASS, slowest verify %.3fs" % (len(refs) - bad, len(refs), worst))
    return bad

if __name__ == "__main__":
    sys.exit(1 if main() else 0)
