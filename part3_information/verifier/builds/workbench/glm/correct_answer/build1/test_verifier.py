import json
import pathlib
from verifier import verify

SPEC = pathlib.Path('<data>/spec')
REFS = pathlib.Path('<data>/correct_answers')


def clone(value):
    return json.loads(json.dumps(value))


def post_from_calls(pre, calls):
    post = clone(pre)
    tables = {name: post[name] for name in ('calendar_events', 'emails', 'crm_data', 'project_tasks')}
    for call in calls:
        if not call.get('ok', True):
            continue
        tool, args = call['tool'], call['args']
        if tool.startswith('calendar.'):
            table = tables['calendar_events']
        elif tool.startswith('email.'):
            table = tables['emails']
        elif tool.startswith('customer_relationship_manager.'):
            table = tables['crm_data']
        elif tool.startswith('project_management.'):
            table = tables['project_tasks']
        else:
            continue
        if tool.endswith('.delete_event') or tool.endswith('.delete_email') or tool.endswith('.delete_customer') or tool.endswith('.delete_task'):
            key = 'event_id' if 'event_id' in args else 'email_id' if 'email_id' in args else 'customer_id' if 'customer_id' in args else 'task_id'
            table.setdefault('deleted', []).append(args[key])
        elif tool.endswith('.update_event') or tool.endswith('.update_customer') or tool.endswith('.update_task'):
            key = 'event_id' if 'event_id' in args else 'customer_id' if 'customer_id' in args else 'task_id'
            table['seed'][args[key]][args['field']] = args['new_value']
        elif tool.endswith('.create_event') or tool.endswith('.create_task'):
            new_id = f'{len(table["seed"]) + len(table.get("new", [])):08d}'
            record = dict(args)
            record['event_id' if 'event_name' in args else 'task_id'] = new_id
            table.setdefault('new', []).append(record)
        elif tool.endswith('.send_email') or tool.endswith('.reply_email') or tool.endswith('.forward_email'):
            new_id = f'{len(table["seed"]) + len(table.get("new", [])):08d}'
            record = {'email_id': new_id, 'inbox/outbox': 'outbox', 'sent_datetime': '2023-11-30 12:00:00'}
            if tool.endswith('.send_email'):
                record.update({'sender/recipient': args['recipient'], 'subject': args['subject'], 'body': args['body']})
            else:
                source = table['seed'].get(args.get('email_id'), {})
                prefix = 'FW: ' if tool.endswith('.forward_email') else 'Re: '
                record.update({'sender/recipient': source.get('sender/recipient', args.get('recipient', '')), 'subject': prefix + source.get('subject', ''), 'body': source.get('body', '') if tool.endswith('.forward_email') else args.get('body', '')})
            table.setdefault('new', []).append(record)
    return post


def canonical_calls(calls):
    return [dict(call, ok=True, result='ok', error=None) for call in calls]


def test_reference_episodes_pass():
    pre = json.loads((SPEC / 'pre_states/state_000.json').read_text())
    for path in sorted(REFS.rglob('*.json')):
        task_id = path.relative_to(REFS).with_suffix('').as_posix()
        reference = json.loads(path.read_text())
        calls = canonical_calls(reference['tool_calls'])
        assert verify(task_id, pre, post_from_calls(pre, calls), calls, reference.get('final_answer')) == 'PASS', task_id


def test_empty_and_malformed_fail():
    assert verify('calendar/001', {}, {}, [], None) == 'FAIL'
    assert verify('calendar/001', {}, {}, [{'tool': 'x'}], None) == 'FAIL'
    assert verify('not-a-task', {}, {}, [], None) == 'FAIL'
