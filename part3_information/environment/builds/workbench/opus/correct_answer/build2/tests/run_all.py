"""Run every test script; exit non-zero if any fails."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

# determinism: two identical episodes give byte-identical traces and states
import env
def episode():
    E = env.Env(); E.reset("multi_domain/201")
    calls = [("analytics.total_visits_count", {"time_min": "2023-09-18"}), ("analytics.get_visitor_information_by_id", {"visitor_id": "417"}),
             ("calendar.create_event", {"event_name": "x", "participant_email": "a@b.c", "event_start": "2023-12-01 13:00", "duration": "30"}),
             ("email.forward_email", {"email_id": "00000001", "recipient": "a@b.c"}), ("analytics.create_plot", {"value_to_plot": "user_engaged"})]
    return json.dumps([E.call(t, a) for t, a in calls], sort_keys=True) + json.dumps(E.state(), sort_keys=True)
assert episode() == episode(), "non-deterministic"
print("determinism OK")

failed = []
for script in ["run_ref.py", "test_cases.py", "test_robustness.py", "test_deep_fuzz.py", "test_drift.py", "test_analytics_branch.py"]:
    args = [sys.executable, os.path.join(HERE, script)] + (["-q"] if script == "run_ref.py" else [])
    r = subprocess.run(args, capture_output=True, text=True)
    print(f"{'ok  ' if r.returncode == 0 else 'FAIL'} {script}: {r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-300:]}")
    if r.returncode:
        failed.append(script); print(r.stdout[-2000:], r.stderr[-2000:])
sys.exit(1 if failed else 0)
