"""Recompute each task's target records from the seed with the documented interpretation
rules and compare them with the ids hard-coded in verifier.EXPECTED."""
import json, os, sys
from datetime import datetime, timedelta
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from verifier import EXPECTED

SPEC = "<data>/spec"
S = json.load(open(os.path.join(SPEC, "pre_states", "state_000.json")))
NOW = datetime(2023, 11, 30)
F = "%Y-%m-%d %H:%M:%S"
EV = sorted(S["calendar_events"]["seed"].values(), key=lambda r: (r["event_start"], r["event_id"]))
EM = sorted(S["emails"]["seed"].values(), key=lambda r: (r["sent_datetime"], r["email_id"]))
TK = list(S["project_tasks"]["seed"].values())
CR = list(S["crm_data"]["seed"].values())
st = lambda r: datetime.strptime(r["event_start"], F)
en = lambda r: st(r) + timedelta(minutes=int(r["duration"]))
day = lambda d: [r for r in EV if r["event_start"].startswith(d)]
def who(n): return [a for a in {r["participant_email"] for r in EV} if a.startswith(n + ".")][0]
def met_within(n, days): return any(n in r["participant_email"] and NOW - timedelta(days=days) < st(r) < NOW for r in EV)
def last_met(n): return max(st(r) for r in EV if n in r["participant_email"] and st(r) < NOW)
def first_free(d, mins=30):
    t = datetime.strptime(d + " 09:00:00", F)
    for r in day(d):
        if st(r) - t >= timedelta(minutes=mins): break
        t = max(t, en(r))
    assert t + timedelta(minutes=mins) <= datetime.strptime(d + " 18:00:00", F)
    return t.strftime(F)
def nxt(name): return [r["event_id"] for r in EV if r["event_name"].lower() == name.lower() and st(r) >= NOW][0]
def emails_from(n, since): return [r["email_id"] for r in EM if r["sender/recipient"].startswith(n + ".") and r["sent_datetime"] >= since]
def latest(pred): return [r for r in EM if pred(r)][-1]["email_id"]
def tasks(n, lst): return sorted(r["task_id"] for r in TK if r["assigned_to_email"].startswith(n + ".") and r["list_name"] == lst)
def urgent(n): return sorted((r["due_date"], r["task_id"]) for r in TK if r["assigned_to_email"].startswith(n + ".") and r["list_name"] != "Completed")[0][1]
def overdue(n): return any(r["assigned_to_email"].startswith(n + ".") and r["list_name"] != "Completed" and r["due_date"] < "2023-11-30" for r in TK)
def crm(**kw): return sorted(r["customer_id"] for r in CR if all(f(r) for f in kw.values()))

derived = {
    "calendar/001": ("del", [day("2023-12-13")[0]["event_id"]]),
    "calendar/016": ("upd", [day("2023-12-08")[-1]["event_id"]]),
    "calendar/021": ("upd", [r["event_id"] for r in day("2023-12-04") if "yuki" in r["participant_email"]][:1]),
    "calendar/030": ("del", [nxt("Year-End Performance Assessment")]),
    "calendar/038": ("del", [nxt("Quarterly Sales Review")]),
    "calendar/039": ("del", [nxt("team evaluation")]),
    "calendar/071": ("del", sorted(r["event_id"] for r in day("2023-12-01") if st(r).hour < 12)),
    "calendar/078": ("del", sorted(r["event_id"] for r in day("2023-12-05") if st(r).hour >= 15)),
    "calendar/093": ("del", sorted(r["event_id"] for r in EV if r["event_name"].lower() == "health & wellness expo" and st(r) >= NOW)),
    "email/014": ("del", sorted(emails_from("nia", "2023-11-26 00:00:00"))),
    "email/017": ("del", sorted(emails_from("nadia", "2023-11-26 00:00:00"))),
    "project_management/033": ("upd", tasks("fatima", "In Review")),
    "project_management/035": ("upd", tasks("fatima", "In Review")),
    "project_management/034": ("upd", tasks("luis", "In Review")),
    "project_management/045": ("upd", tasks("santiago", "In Progress")),
    "project_management/058": ("upd", tasks("santiago", "In Progress")),
    "project_management/048": ("upd", tasks("chenwei", "In Progress")),
    "project_management/054": ("upd", tasks("jinsoo", "In Progress")),
    "project_management/072": ("upd", [urgent("nia")]),
    "project_management/073": ("upd", [urgent("anaya")]),
    "project_management/078": ("upd", [urgent("fatima")]),
    "customer_relationship_manager/042": ("upd", crm(a=lambda r: "nadia" in r["assigned_to_email"], b=lambda r: r["status"] == "Lead", c=lambda r: r["product_interest"] == "Training")),
    "customer_relationship_manager/047": ("upd", crm(a=lambda r: "lena" in r["assigned_to_email"], b=lambda r: r["status"] == "Lead", c=lambda r: r["product_interest"] == "Services")),
    "customer_relationship_manager/052": ("upd", crm(a=lambda r: "nadia" in r["assigned_to_email"], b=lambda r: r["status"] in ("Qualified", "Proposal"), c=lambda r: r["product_interest"] == "Consulting")),
    "customer_relationship_manager/063": ("del", crm(a=lambda r: "lena" in r["assigned_to_email"], b=lambda r: r["status"] == "Qualified", c=lambda r: r["product_interest"] == "Hardware")),
    "customer_relationship_manager/071": ("upd", crm(b=lambda r: r["status"] == "Proposal", c=lambda r: r["product_interest"] == "Software", d=lambda r: r["last_contact_date"] < "2023-10-19")),
    "customer_relationship_manager/077": ("upd", crm(b=lambda r: r["status"] == "Proposal", c=lambda r: r["product_interest"] == "Software", d=lambda r: r["last_contact_date"] < "2023-10-19")),
    "customer_relationship_manager/078": ("upd", crm(b=lambda r: r["status"] == "Proposal", c=lambda r: r["product_interest"] == "Hardware", d=lambda r: r["last_contact_date"] < "2023-10-26")),
}
for n, k in [("Quinn Harris", "004"), ("Jordan Jones", "008"), ("Jamie Davis", "009"), ("Jamie Martin", "039")]:
    derived["customer_relationship_manager/" + k] = ("upd", crm(a=lambda r, n=n: r["customer_name"] == n))
derived["customer_relationship_manager/019"] = ("del", crm(a=lambda r: r["customer_name"] == "Jaden White"))

bad = 0
for tid, (kind, ids) in derived.items():
    for table, spec in EXPECTED[tid].items():
        got = sorted(spec.get("delete", [])) if kind == "del" else sorted(spec.get("update", {}))
        if got != ids:
            bad += 1; print("MISMATCH", tid, table, got, ids)
    if not EXPECTED[tid] and ids:
        bad += 1; print("MISMATCH", tid, "expected no change but derived", ids)

# conditions and derived values used by creation tasks
facts = {
    "first free slot 2023-12-01": first_free("2023-12-01"),
    "met sofia in 3 days (060 -> no change)": met_within("sofia", 3),
    "met amir in 4 days (064 -> book)": met_within("amir", 4),
    "met carlos in 7 days (069 -> book)": met_within("carlos", 7),
    "fatima last met": str(last_met("fatima")),
    "yuki last met": str(last_met("yuki")),
    "yuki emails since 11-28 (044 -> book)": emails_from("yuki", "2023-11-28 00:00:00"),
    "kofi overdue (071 -> overdue email)": overdue("kofi"),
    "olga overdue (084 -> book)": overdue("olga"),
    "carlos overdue (089 -> no change)": overdue("carlos"),
    "most completed front end": sorted({r["assigned_to_email"] for r in TK}, key=lambda a: -sum(r["assigned_to_email"] == a and r["board"] == "Front end" and r["list_name"] == "Completed" for r in TK))[0],
    "037 raj last IT briefing": latest(lambda r: r["sender/recipient"].startswith("raj.") and "update on it systems update briefing" in r["subject"].lower()),
    "049 nia intro call last week": [r["email_id"] for r in EM if r["sender/recipient"].startswith("nia.") and "introductory call" in r["subject"].lower() and "2023-11-20" <= r["sent_datetime"][:10] <= "2023-11-26"],
    "054 latest form button": latest(lambda r: "task update on add animation to form submission button" in r["subject"].lower()),
    "056 latest logo blog": latest(lambda r: "task update on design logo for blog" in r["subject"].lower()),
    "068 akira latest": latest(lambda r: r["sender/recipient"].startswith("akira.")),
    "069 olga latest": latest(lambda r: r["sender/recipient"].startswith("olga.")),
    "072 last IT briefing": latest(lambda r: "update on it systems update briefing" in r["subject"].lower()),
    "082 chenwei latest": latest(lambda r: r["sender/recipient"].startswith("chenwei.")),
    "086 amir latest": latest(lambda r: r["sender/recipient"].startswith("amir.")),
    "020 Oct 19 supply chain sender": [r["sender/recipient"] for r in EM if r["sent_datetime"].startswith("2023-10-19") and "supply chain enhancement workshop" in r["subject"].lower()],
}
for k, v in facts.items():
    print(f"{k}: {v}")
print("ALL OK" if not bad else f"{bad} MISMATCHES")
