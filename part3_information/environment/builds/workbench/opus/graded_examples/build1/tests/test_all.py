import json, os, sys, copy
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from env import Env
from verifier import verify
from golden import G, P, se, fw, rp, de, ce, ut, uc, dm, ct
SPEC = '<data>/spec'
tasks = [t['task_id'] for t in json.load(open(SPEC + '/tasks.json'))]
assert set(tasks) == set(G), set(tasks) ^ set(G)

def run(task, calls):
    env = Env(); env.reset(task); pre = env.state(); trace = []
    for tool, args in calls:
        trace.append(env.call(tool, args))
    return pre, env.state(), trace

fails = 0
def check(task, calls, want, label):
    global fails
    pre, post, trace = run(task, calls)
    bad_calls = [t for t in trace if not t['ok']]
    v = verify(task, pre, post, trace, None)
    if v != want:
        fails += 1
        print('MISMATCH', label, task, 'want', want, 'got', v, [ (t['tool'], t['error']) for t in bad_calls])
    return pre, post, trace

# 1. golden solutions pass, and every golden call succeeds
for t in tasks:
    pre, post, trace = check(t, G[t], 'PASS', 'golden')
    assert all(x['ok'] for x in trace), (t, trace)
# 2. doing nothing fails exactly when something is required
for t in tasks:
    check(t, [], 'PASS' if not G[t] else 'FAIL', 'noop')
# 3. extra side effects fail
extra = [se(P['nadia'], 'Update', 'Draft')]
for t in tasks:
    check(t, G[t] + extra, 'FAIL', 'extra-send')
    check(t, G[t] + [('analytics.create_plot', {'time_min': '2023-11-01', 'time_max': '2023-11-29', 'value_to_plot': 'total_visits', 'plot_type': 'line'})], 'FAIL', 'plot')
    check(t, G[t] + [uc('00000000', 'notes', 'x')], 'FAIL', 'extra-update')
    # send then delete the sent email -> still FAIL
    check(t, G[t] + [se(P['nadia'], 'Update', 'Draft'), dm('00000500' if not any(c[0].startswith('email.') and c[0] != 'email.delete_email' for c in G[t]) else '00000501')], 'FAIL', 'send-delete')
    # delete + recreate an unrelated event -> FAIL
    check(t, [de('00000299'), ce('New Employee Onboarding', 'sofia.santos@atlas.com', '2023-10-31 14:30:00', '90')] + G[t], 'FAIL', 'del-recreate')
    # read-only calls are fine
    check(t, [('calendar.search_events', {'query': 'a'}), ('email.search_emails', {'query': 'update'}), ('project_management.search_tasks', {'list_name': 'In Progress'}), ('no_such_tool', {})] + G[t], 'PASS', 'reads')
    # no-op write is fine
    check(t, G[t] + [ut('00000001', 'list_name', 'Completed')], 'PASS', 'noop-write')
    # transient change to unrelated record, reverted -> PASS
    check(t, [ut('00000000', 'due_date', '2023-12-31'), ut('00000000', 'due_date', '2023-11-28')] + G[t], 'PASS', 'revert')
    # duplicate of each create/send -> FAIL
    if any(c[0] in ('email.send_email', 'email.forward_email', 'email.reply_email', 'calendar.create_event', 'project_management.create_task') for c in G[t]):
        check(t, G[t] + G[t], 'FAIL', 'dup')
# 4. tampering: correct post without trace; trace without post
for t in tasks:
    if not G[t]:
        continue
    pre, post, trace = run(t, G[t])
    if verify(t, pre, post, [], None) != 'FAIL': fails += 1; print('MISMATCH tamper-notrace', t)
    if verify(t, pre, pre, trace, None) != 'FAIL': fails += 1; print('MISMATCH tamper-nopost', t)
    p2 = copy.deepcopy(post); p2['analytics_data']['rows'] = 999
    if verify(t, pre, p2, trace, None) != 'FAIL': fails += 1; print('MISMATCH tamper-analytics', t)
print('done, mismatches:', fails)
