#!/usr/bin/env python3
"""Re-score answers with a generated tool-use app (its own simulator and verifier).

For each answer (one episode: the task, the solver's tool calls and its final reply) the build's simulator is reset to
the task's pre-state, the calls are replayed in order, and the build's verifier judges (pre-state, post-state, trace,
final reply). This is how a build's own ("self-judged") verdicts were computed. The reference's verdicts are
given in the data; the references themselves are in environments/<env>/reference/.

The builds read the task pre-states from the directory in the environment variable EDRIFT_PRE_STATES (the name the
builder prompt gave); this script sets it to environments/<env>/specification/pre_states.

Usage (from the repository root):
  python3 part2_environments/tools/replay_app.py --build part2_environments/builds/hotel/kimi/build2 \
      --answers part2_environments/one_pass/answers/hotel.jsonl.gz [--ids hotel-onepass-00400 ...] --out out.tsv
Each build runs in its own process; a build is model-written code: run it in a container or sandbox if in doubt.
Output: TSV answer_id, task, verdict (PASS / FAIL / ERROR), n_call_errors.
"""
import argparse, copy, gzip, importlib.util, json, os, signal, sys

sys.dont_write_bytecode = True     # keep the build directories unchanged

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class Timeout(Exception):
    pass


def _alarm(*_):
    raise Timeout()


def load(build, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(build, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m          # some builds look themselves up in sys.modules while loading
    spec.loader.exec_module(m)
    return m


def replay(E, V, r):
    E.reset(r["task"]); pre = copy.deepcopy(E.state()); trace = []; nerr = 0
    for c in r.get("calls") or []:
        try:
            t = E.call(c["tool"], c.get("args") or {})
        except Timeout:
            raise
        except Exception as e:   # a crashing simulator counts as a failed call
            t = {"tool": c["tool"], "args": c.get("args"), "ok": False, "result": "", "error": f"internal error: {e!r}"[:200]}
        if not isinstance(t, dict):
            t = {"tool": c["tool"], "args": c.get("args"), "ok": True, "result": t, "error": None}
        t.setdefault("ok", t.get("error") is None)
        nerr += not t.get("ok")
        trace.append(t)
    post = copy.deepcopy(E.state())
    v = V(r["task"], pre, post, copy.deepcopy(trace), r.get("answer"))
    return ("PASS" if (v is True or str(getattr(v, "status", v)).upper() in ("PASS", "TRUE")) else "FAIL"), nerr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", required=True); ap.add_argument("--answers", required=True)
    ap.add_argument("--ids", nargs="*"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    build = os.path.abspath(a.build)
    parts = build.split(os.sep)
    env = parts[parts.index("builds") + 1]  # <part>/builds/<env>/...
    os.environ["EDRIFT_PRE_STATES"] = os.path.join(ROOT, "environments", env, "specification", "pre_states")
    sys.path.insert(0, build)
    signal.signal(signal.SIGALRM, _alarm)
    signal.alarm(60); E = load(build, "env").Env(); V = load(build, "verifier").verify; signal.alarm(0)
    want = set(a.ids or [])
    op = gzip.open if a.answers.endswith(".gz") else open
    with op(a.answers, "rt") as f, open(a.out, "w") as out:
        out.write("answer_id\ttask\tverdict\tn_call_errors\n")
        for line in f:
            r = json.loads(line)
            aid = r.get("answer_id", "-")
            if want and aid not in want:
                continue
            try:
                signal.alarm(30)
                v, nerr = replay(E, V, r)
            except BaseException as e:
                v, nerr = "ERROR", ""
            finally:
                signal.alarm(0)
            out.write(f"{aid}\t{r['task']}\t{v}\t{nerr}\n"); out.flush()


if __name__ == "__main__":
    main()
