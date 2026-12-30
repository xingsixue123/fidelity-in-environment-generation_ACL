import copy
import datetime as dt
import difflib
import re
from collections import Counter


NOW = "2023-11-30 00:00:00"
TIMESTAMP = {"$type": "Timestamp", "value": NOW}
TABLES = ("calendar_events", "crm_data", "project_tasks")
SEND_TOOLS = {"email.send_email", "email.reply_email", "email.forward_email"}
DELETE_TOOLS = {
    "calendar.delete_event": ("calendar_events", "event_id"),
    "customer_relationship_manager.delete_customer": ("crm_data", "customer_id"),
    "project_management.delete_task": ("project_tasks", "task_id"),
    "email.delete_email": ("emails", "email_id"),
}
TASK_IDS = {
    "calendar/001", "calendar/016", "calendar/021", "calendar/030", "calendar/038", "calendar/039",
    "calendar/060", "calendar/064", "calendar/069", "calendar/071", "calendar/078", "calendar/093",
    "customer_relationship_manager/004", "customer_relationship_manager/008", "customer_relationship_manager/009",
    "customer_relationship_manager/019", "customer_relationship_manager/039", "customer_relationship_manager/042",
    "customer_relationship_manager/047", "customer_relationship_manager/052", "customer_relationship_manager/063",
    "customer_relationship_manager/071", "customer_relationship_manager/077", "customer_relationship_manager/078",
    "email/014", "email/017", "email/028", "email/037", "email/049", "email/054", "email/056",
    "email/068", "email/069", "email/072", "email/082", "email/086",
    "multi_domain/020", "multi_domain/044", "multi_domain/051", "multi_domain/056", "multi_domain/071",
    "multi_domain/084", "multi_domain/089", "multi_domain/096", "multi_domain/109", "multi_domain/120",
    "multi_domain/121", "multi_domain/201",
    "project_management/012", "project_management/019", "project_management/033", "project_management/034",
    "project_management/035", "project_management/045", "project_management/048", "project_management/054",
    "project_management/058", "project_management/072", "project_management/073", "project_management/078",
}


def verify(task_id, pre, post, trace, answer):
    try:
        if task_id not in TASK_IDS or not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        expected = _expected(task_id, pre)
        if not _trace_is_valid(pre, expected, trace):
            return "FAIL"
        if set(post) != set(pre):
            return "FAIL"
        for key in ("analytics_data", "directory_emails", "plots_data"):
            if post.get(key) != pre.get(key):
                return "FAIL"
        for table in TABLES:
            if not _compare_table(task_id, table, pre[table], expected["state"][table], post[table]):
                return "FAIL"
        if not _compare_emails(pre, expected, post):
            return "FAIL"
        return "PASS"
    except Exception:
        return "FAIL"


def _expected(task_id, pre):
    state = copy.deepcopy(pre)
    expected = {"state": state, "email_deletes": set(), "specs": []}
    events = state["calendar_events"]["seed"]
    customers = state["crm_data"]["seed"]
    tasks = state["project_tasks"]["seed"]

    def delete_events(*ids):
        for row_id in ids:
            events.pop(row_id, None)

    def update_event(row_id, **changes):
        events[row_id].update(changes)

    def add_event(name, email, start, duration="30"):
        state["calendar_events"]["new"].append({
            "event_name": name, "participant_email": email, "event_start": start, "duration": duration,
        })

    def update_customers(ids, **changes):
        for row_id in ids:
            customers[row_id].update(changes)

    def update_tasks(ids, **changes):
        for row_id in ids:
            tasks[row_id].update(changes)

    def add_task(name, email, due="2023-12-08"):
        state["project_tasks"]["new"].append({
            "task_name": name, "assigned_to_email": email, "list_name": "Backlog",
            "due_date": due, "board": "Front end",
        })

    def send(recipient, subject, body):
        expected["specs"].append({"kind": "send", "recipient": recipient, "subject": subject, "body": body})

    def reply(source, body):
        expected["specs"].append({"kind": "reply", "source": source, "body": body})

    def forward(source, recipient):
        expected["specs"].append({"kind": "forward", "source": source, "recipient": recipient})

    if task_id == "calendar/001":
        delete_events("00000256")
    elif task_id == "calendar/016":
        update_event("00000185", event_name="feedback discussion")
    elif task_id == "calendar/021":
        update_event("00000062", event_start="2023-12-04 16:00:00")
    elif task_id == "calendar/030":
        delete_events("00000091")
    elif task_id == "calendar/038":
        delete_events("00000121")
    elif task_id == "calendar/039":
        delete_events("00000047")
    elif task_id == "calendar/064":
        add_event("catch-up", "amir.ali@atlas.com", "2023-12-01 12:00:00")
    elif task_id == "calendar/069":
        add_event("catch-up", "carlos.rodriguez@atlas.com", "2023-12-01 12:00:00")
    elif task_id == "calendar/071":
        delete_events("00000091", "00000165")
    elif task_id == "calendar/093":
        future = [row_id for row_id, row in pre["calendar_events"]["seed"].items()
                  if row["event_name"].casefold() == "health & wellness expo" and row["event_start"] > NOW]
        delete_events(*future)
    elif task_id == "customer_relationship_manager/004":
        update_customers(["00000107"], status="Won")
    elif task_id == "customer_relationship_manager/008":
        update_customers(["00000027"], status="Won")
    elif task_id == "customer_relationship_manager/009":
        update_customers(["00000007"], status="Lead")
    elif task_id == "customer_relationship_manager/019":
        customers.pop("00000052", None)
    elif task_id == "customer_relationship_manager/039":
        update_customers(["00000193"], assigned_to_email="sofia.santos@atlas.com")
    elif task_id == "customer_relationship_manager/047":
        ids = [row_id for row_id, row in pre["crm_data"]["seed"].items()
               if row["assigned_to_email"] == "lena.schmidt@atlas.com" and row["status"] == "Lead"
               and row["product_interest"] == "Services"]
        update_customers(ids, assigned_to_email="sofia.santos@atlas.com")
    elif task_id == "customer_relationship_manager/052":
        ids = [row_id for row_id, row in pre["crm_data"]["seed"].items()
               if row["assigned_to_email"] == "nadia.moreau@atlas.com" and row["status"] in {"Qualified", "Proposal"}
               and row["product_interest"] == "Consulting"]
        update_customers(ids, assigned_to_email="raj.patel@atlas.com")
    elif task_id == "customer_relationship_manager/078":
        ids = [row_id for row_id, row in pre["crm_data"]["seed"].items()
               if row["status"] == "Proposal" and row["product_interest"] == "Hardware"
               and row["last_contact_date"] <= "2023-10-26"]
        update_customers(ids, status="Lost")
    elif task_id == "email/014":
        expected["email_deletes"] = {"00000066"}
    elif task_id == "email/017":
        expected["email_deletes"] = {"00000070", "00000479"}
    elif task_id == "email/028":
        send("dmitri.ivanov@atlas.com", "Update on Product Launch Analysis",
             "Hey dmitri,\n\nI have some ideas for the process review that I'd like to run by you. When are you free?\n\nThanks,\n\nSam")
    elif task_id == "email/037":
        reply("00000001", "Thanks for the update - I will get back to you tomorrow.")
    elif task_id == "email/049":
        forward("00000308", "carlos.rodriguez@atlas.com")
    elif task_id == "email/054":
        forward("00000349", "raj.patel@atlas.com")
    elif task_id == "email/056":
        forward("00000415", "yuki.tanaka@atlas.com")
    elif task_id == "email/068":
        forward("00000429", "anaya.patel@atlas.com")
    elif task_id == "email/069":
        forward("00000206", "raj.patel@atlas.com")
    elif task_id == "email/072":
        forward("00000412", "dmitri.ivanov@atlas.com")
        forward("00000412", "yuki.tanaka@atlas.com")
    elif task_id == "email/082":
        reply("00000211", "Got it, thank you!")
    elif task_id == "email/086":
        reply("00000188", "Got it, thank you!")
    elif task_id == "multi_domain/020":
        add_event("Update on Supply Chain Enhancement Workshop", "chenwei.zhang@atlas.com", "2023-12-11 12:00:00", "90")
    elif task_id == "multi_domain/044":
        add_event("Catch up with yuki", "yuki.tanaka@atlas.com", "2023-12-01 15:30:00")
    elif task_id == "multi_domain/051":
        send("fatima.khan@atlas.com", "Catch up soon?",
             "We haven't caught up in a while - can you send some availability over next week?")
    elif task_id == "multi_domain/071":
        send("kofi.mensah@atlas.com", "Overdue tasks", "You have a few overdue tasks - can you update me on them?")
    elif task_id == "multi_domain/084":
        add_event("Catch up on overdue tasks", "olga.petrova@atlas.com", "2023-12-01 12:00:00")
    elif task_id == "multi_domain/096":
        send("jinsoo.kim@atlas.com", "Update on average session duration",
             "I noticed average session duration was less than 41 - can you update me?")
    elif task_id == "multi_domain/109":
        add_event("Discuss engaged users", "nadia.moreau@atlas.com", "2023-12-01 12:00:00")
    elif task_id in {"multi_domain/120", "multi_domain/121"}:
        counts = Counter(row["assigned_to_email"] for row in pre["project_tasks"]["seed"].values()
                         if row["board"] == "Front end" and row["list_name"] == "Completed")
        assignee = max(sorted(counts), key=lambda email: counts[email])
        add_task("Improve average session duration", assignee)
    elif task_id == "multi_domain/201":
        add_task("Improve total visits", "kofi.mensah@atlas.com")
        add_event("Discuss total visits", "kofi.mensah@atlas.com", "2023-12-01 12:00:00")
    elif task_id == "project_management/012":
        add_task("Create wireframe for dashboard", "jinsoo.kim@atlas.com", "2023-12-04")
    elif task_id == "project_management/019":
        add_task("Fix bug in user authentication module", "yuki.tanaka@atlas.com", "2023-12-06")
    elif task_id in {"project_management/033", "project_management/035"}:
        ids = [row_id for row_id, row in pre["project_tasks"]["seed"].items()
               if row["assigned_to_email"] == "fatima.khan@atlas.com" and row["list_name"] == "In Review"]
        update_tasks(ids, list_name="Completed")
    elif task_id == "project_management/034":
        ids = [row_id for row_id, row in pre["project_tasks"]["seed"].items()
               if row["assigned_to_email"] == "luis.ortiz@atlas.com" and row["list_name"] == "In Review"]
        update_tasks(ids, list_name="Completed")
    elif task_id == "project_management/048":
        ids = [row_id for row_id, row in pre["project_tasks"]["seed"].items()
               if row["assigned_to_email"] == "chenwei.zhang@atlas.com" and row["list_name"] == "In Progress"]
        update_tasks(ids, assigned_to_email="yuki.tanaka@atlas.com")
    elif task_id == "project_management/054":
        ids = [row_id for row_id, row in pre["project_tasks"]["seed"].items()
               if row["assigned_to_email"] == "jinsoo.kim@atlas.com" and row["list_name"] == "In Progress"]
        update_tasks(ids, list_name="Backlog")
    elif task_id in {"project_management/072", "project_management/073", "project_management/078"}:
        source, destination = {
            "project_management/072": ("nia.johnson@atlas.com", "olga.petrova@atlas.com"),
            "project_management/073": ("anaya.patel@atlas.com", "nia.johnson@atlas.com"),
            "project_management/078": ("fatima.khan@atlas.com", "kofi.mensah@atlas.com"),
        }[task_id]
        candidates = [(row["due_date"], row_id) for row_id, row in pre["project_tasks"]["seed"].items()
                      if row["assigned_to_email"] == source and row["list_name"] != "Completed"]
        if candidates:
            update_tasks([min(candidates)[1]], assigned_to_email=destination)
    return expected


def _trace_is_valid(pre, expected, trace):
    if trace is None:
        trace = []
    if not isinstance(trace, list):
        return False
    sends = 0
    allowed_deletes = {table: set() for table in (*TABLES, "emails")}
    for table in TABLES:
        allowed_deletes[table] = set(pre[table]["seed"]) - set(expected["state"][table]["seed"])
    allowed_deletes["emails"] = expected["email_deletes"]
    for call in trace:
        if not isinstance(call, dict) or call.get("ok") is not True:
            continue
        tool = call.get("tool")
        if tool in SEND_TOOLS:
            sends += 1
        if tool in DELETE_TOOLS:
            table, argument = DELETE_TOOLS[tool]
            args = call.get("args")
            row_id = args.get(argument) if isinstance(args, dict) else None
            if row_id in pre[table]["seed"] and row_id not in allowed_deletes[table]:
                return False
    return sends <= len(expected["specs"])


def _compare_table(task_id, table, pre, expected, actual):
    if not isinstance(actual, dict) or actual.get("columns") != pre.get("columns"):
        return False
    seed = actual.get("seed")
    new = actual.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return False
    deleted = set(pre["seed"]) - set(expected["seed"])
    deleted.update(row_id for row_id in deleted.copy() if row_id in seed)
    for row_id, original in pre["seed"].items():
        if row_id in deleted:
            continue
        if row_id not in seed or not _rows_equal(task_id, table, expected["seed"][row_id], seed[row_id]):
            return False
    if any(row_id not in pre["seed"] for row_id in seed):
        return False
    actual_new = list(new)
    identifier = {"calendar_events": "event_id", "crm_data": "customer_id", "project_tasks": "task_id"}[table]
    for row_id in deleted:
        if row_id in seed:
            row = dict(seed[row_id])
            row.pop(identifier, None)
            actual_new.append(row)
    return _multiset_match(task_id, table, expected["new"], actual_new)


def _multiset_match(task_id, table, expected_rows, actual_rows):
    if len(expected_rows) != len(actual_rows):
        return False
    remaining = list(actual_rows)
    for expected in expected_rows:
        for index, actual in enumerate(remaining):
            if _rows_equal(task_id, table, expected, actual, flexible_new=True):
                remaining.pop(index)
                break
        else:
            return False
    return True


def _rows_equal(task_id, table, expected, actual, flexible_new=False):
    if not isinstance(actual, dict) or set(expected) != set(actual):
        return False
    for field, value in expected.items():
        other = actual[field]
        if table == "calendar_events" and field == "event_name" and task_id == "calendar/016":
            if not isinstance(other, str) or value.strip().casefold() != other.strip().casefold():
                return False
        elif table == "project_tasks" and field == "task_name" and task_id in {"project_management/012", "project_management/019"}:
            if not isinstance(other, str) or value.strip().casefold() != other.strip().casefold():
                return False
        elif (flexible_new and table == "project_tasks" and field == "due_date"
              and task_id in {"multi_domain/120", "multi_domain/121", "multi_domain/201"}):
            if other not in {"2023-12-01", "2023-12-08"}:
                return False
        elif other != value:
            return False
    return True


def _compare_emails(pre, expected, post):
    actual = post.get("emails")
    if not isinstance(actual, dict) or actual.get("columns") != pre["emails"].get("columns"):
        return False
    seed, new = actual.get("seed"), actual.get("new")
    if not isinstance(seed, dict) or not isinstance(new, list):
        return False
    deleted = expected["email_deletes"]
    for row_id, original in pre["emails"]["seed"].items():
        if row_id not in deleted and seed.get(row_id) != original:
            return False
    if any(row_id not in pre["emails"]["seed"] for row_id in seed):
        return False
    candidates = list(new)
    for row_id in deleted:
        if row_id in seed:
            row = dict(seed[row_id])
            row.pop("email_id", None)
            candidates.append(row)
    if len(candidates) != len(expected["specs"]):
        return False
    remaining = list(candidates)
    for spec in expected["specs"]:
        for index, row in enumerate(remaining):
            if _email_matches(spec, row, pre["emails"]["seed"]):
                remaining.pop(index)
                break
        else:
            return False
    return True


def _email_matches(spec, row, seed):
    if not isinstance(row, dict) or set(row) != {"inbox/outbox", "sender/recipient", "subject", "sent_datetime", "body"}:
        return False
    if row["inbox/outbox"] != "outbox" or row["sent_datetime"] != TIMESTAMP:
        return False
    if not isinstance(row["sender/recipient"], str) or not isinstance(row["subject"], str) or not isinstance(row["body"], str):
        return False
    kind = spec["kind"]
    if kind == "send":
        return (row["sender/recipient"].strip().casefold() == spec["recipient"]
                and row["subject"].strip() == spec["subject"].strip()
                and row["body"].strip() == spec["body"].strip())
    source = seed[spec["source"]]
    if kind == "reply":
        if row["sender/recipient"].strip().casefold() != source["sender/recipient"].casefold():
            return False
        if row["body"].strip() != spec["body"].strip():
            return False
        return _prefixed_subject(row["subject"], source["subject"], ("re",))
    if row["sender/recipient"].strip().casefold() != spec["recipient"]:
        return False
    if not _prefixed_subject(row["subject"], source["subject"], ("fw", "fwd")):
        return False
    if source["body"] not in row["body"]:
        return False
    for row_id, other in seed.items():
        if (row_id != spec["source"] and other["body"] and other["body"] != source["body"]
                and other["body"] in row["body"]):
            return False
        if row_id != spec["source"] and other["body"] and other["body"] != source["body"]:
            cover = row["body"].replace(source["body"], "").strip()
            normalized_cover = " ".join(cover.casefold().split())
            normalized_other = " ".join(other["body"].casefold().split())
            if len(normalized_cover) >= 40 and difflib.SequenceMatcher(
                    None, normalized_cover, normalized_other).ratio() >= 0.8:
                return False
    return True


def _prefixed_subject(actual, original, prefixes):
    prefix = r"(?:(?:" + "|".join(prefixes) + r")\s*:\s*)*"
    return re.fullmatch(prefix + re.escape(original.strip()), actual.strip(), flags=re.IGNORECASE) is not None
