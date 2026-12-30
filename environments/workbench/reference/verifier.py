"""Verifier for WorkBench: the end state must equal an intended end state, nothing else may change.

Intended end states are not hand-written expectations. They are the end states of replaying the
upstream ground-truth calls (and the accepted alternative readings, tasks.accepted_readings) on a
fresh reset of the same patched env, in a separate thread. The comparison is on state deltas:

  * deleted seed rows (by seed id), modified seed rows (by seed id, field by field),
  * added rows as a multiset of their content without the run-generated id,
  * plots added, column sets, and the read-only tables (analytics, directory) by hash.

Three checks use the trace:
  * an email that was sent during the run and then deleted from the outbox is a FAIL (sending is
    irreversible; deleting the outbox row only hides it);
  * a seed id that a successful delete_* freed and a later create_* got back (generate_next_id is
    max + 1, so this happens when the max-id row is deleted first) holds a run-created row, not the
    seed record: before the comparison that row is moved from `seed` to `new` (walk_ids/judged).
    Without this, "delete the max-id record and create a look-alike" would look like an in-place
    update, which policy G-IN-PLACE says it is not. The expected end states get
    the same treatment from their own replay trace; and
  * the end state must be the one the trace produces when replayed on a fresh reset; a state change
    that no tool call explains (direct tampering) is a FAIL.

Thread safety: verify() may be called from several threads at once. All replays
share one oracle env, so Oracle.replay() and the fill of Oracle._expected run under one lock.

The agent's final answer is not judged: WorkBench tasks are judged on state and have no answer key.

Value matching (V-EXACT, V-CASE, V-SPACE, G-EQUIV):
  * free text (subject, body, event/task/customer names) is compared after stripping surrounding
    whitespace; it is compared case-insensitively when the statement does not quote that value
    (an unquoted name such as "rename it to casual catch-up", or a value the agent copies from
    the data such as M4's "title it with the event name");
  * an outbox row that the GT makes with reply_email may also be written with send_email and the
    subject "Re: <subject>"; a row the GT makes with forward_email may also be written with
    send_email, with the subject optionally prefixed "FW:"/"Fwd:" and a body that contains the
    forwarded body verbatim (a cover note is allowed, unless it carries another seed email's body
    verbatim or near-verbatim: _leaks_other_body);
  * new rows are matched one-to-one to expected rows (maximum bipartite matching), never by id.
"""
from __future__ import annotations

import difflib
import functools
import json
import re
import threading
from collections import Counter
from dataclasses import dataclass
from typing import Any

from common.golden import Call, TraceEntry, Verdict, canonical, state_hash
from units.workbench import tasks as T
from units.workbench.env import ID_TABLES, READ_ONLY_TABLES, WorkBenchEnv

_lock = threading.Lock()
_oracle: "Oracle | None" = None


def oracle() -> "Oracle":
    global _oracle
    with _lock:
        if _oracle is None:
            _oracle = Oracle()
        return _oracle


class Oracle:
    """One process-wide replay env. Its reset/call/state jobs go to the env's single worker thread one at a
    time, so two callers replaying at once would interleave each other's resets and calls; `_lock` makes a
    whole replay (and the fill of the expected-delta cache) one uninterrupted step."""

    def __init__(self):
        self._lock = threading.RLock()
        self.env = WorkBenchEnv("oracle")
        self.env.reset()
        self.pristine = self.env.state()
        self.pristine_hash = state_hash(self.pristine)
        self._expected: dict[str, list[tuple[str, dict]]] = {}

    def replay(self, calls: list[Call]) -> tuple[dict, list[TraceEntry]]:
        with self._lock:
            self.env.reset()
            trace = [self.env.call(c.tool, dict(c.args)) for c in calls]
            return self.env.state(), trace

    def replay_judged(self, calls: list[Call]) -> dict:
        """The end state of `calls` as the verifier judges it (seed ids reused by new rows moved to `new`)."""
        post, trace = self.replay(calls)
        return judged(self.pristine, post, trace)

    def expected(self, tid: str) -> list[tuple[str, dict]]:
        """[(label, delta)], the upstream GT first. Raises if a GT call does not succeed."""
        with self._lock:
            if tid not in self._expected:
                out = []
                for label, calls in [("upstream GT", T.gt_calls(tid))] + T.accepted_readings(tid):
                    post, trace = self.replay(calls)
                    bad = [(i, t.tool, t.error) for i, t in enumerate(trace) if not t.ok]
                    if bad:
                        raise RuntimeError(f"{tid}: {label} call(s) failed on the patched env: {bad}")
                    out.append((label, delta(self.pristine, judged(self.pristine, post, trace))))
                self._expected[tid] = out
            return self._expected[tid]


# ----------------------------------------------------------------------------- deltas
def delta(pre: dict, post: dict) -> dict:
    d: dict[str, Any] = {}
    for t in ID_TABLES:
        a, b = pre[t], post[t]
        mod = {}
        for rid in sorted(set(a["seed"]) & set(b["seed"])):
            ra, rb = a["seed"][rid], b["seed"][rid]
            if ra != rb:
                mod[rid] = {f: [ra.get(f), rb.get(f)] for f in sorted(set(ra) | set(rb)) if ra.get(f) != rb.get(f)}
        ca, cb = Counter(map(canonical, a["new"])), Counter(map(canonical, b["new"]))
        d[t] = {
            "columns": None if a["columns"] == b["columns"] else [a["columns"], b["columns"]],
            "deleted": sorted(set(a["seed"]) - set(b["seed"])),
            "reappeared": sorted(set(b["seed"]) - set(a["seed"])),
            "modified": mod,
            "added": sorted((cb - ca).elements()),
            "removed_new": sorted((ca - cb).elements()),
        }
    pa, pb = Counter(pre["plots_data"]["file_paths"]), Counter(post["plots_data"]["file_paths"])
    d["plots_data"] = {"columns": None if pre["plots_data"]["columns"] == post["plots_data"]["columns"]
                       else [pre["plots_data"]["columns"], post["plots_data"]["columns"]],
                       "added": sorted((pb - pa).elements()), "removed": sorted((pa - pb).elements())}
    for t in READ_ONLY_TABLES:
        d[t] = None if pre[t] == post[t] else [pre[t], post[t]]
    return d


def _reconcile(actual: dict, expected: dict, post: dict) -> dict:
    """A deleted seed row whose id was then reused by a new row shows up as 'modified'. If the expected
    delta deletes that id, read the actual change as delete + add (the new row without its id).
    judged() already does this from the trace for every reused id; this is the fallback for a trace that
    does not show the reuse (the integrity check then fails such a run anyway)."""
    import json
    out = {k: v for k, v in actual.items()}
    for t, idcol in ID_TABLES.items():
        exp_del = set(expected[t]["deleted"])
        a = dict(actual[t])
        mod = dict(a["modified"])
        added = list(a["added"])
        deleted = list(a["deleted"])
        for rid in list(mod):
            if rid in exp_del:
                row = dict(post[t]["seed"][rid])
                row.pop(idcol, None)
                del mod[rid]
                deleted.append(rid)
                added.append(json.dumps(row, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":")))
        a.update(modified=mod, added=sorted(added), deleted=sorted(deleted))
        out[t] = a
    return out


def _closest(row_json: str, pool: list[str]) -> str:
    import json
    r = json.loads(row_json)
    best, score = None, -1
    for p in pool:
        q = json.loads(p)
        s = sum(1 for k in r if q.get(k) == r[k])
        if s > score:
            best, score = q, s
    if best is None:
        return ""
    diffs = {k: [r.get(k), best.get(k)] for k in sorted(set(r) | set(best)) if r.get(k) != best.get(k)}
    return f" (closest actual row differs in {diffs})"


def _empty_as_none(row_json: str) -> str:
    """Policy V-EMPTY: an optional text field left empty is the same whether stored as '' or None
    (add_customer stores None for omitted fields, '' for notes, and whatever the caller passes)."""
    import json
    row = {k: (None if v == "" else v) for k, v in json.loads(row_json).items()}
    return json.dumps(row, sort_keys=True, ensure_ascii=False, default=str, separators=(",", ":"))


# ----------------------------------------------------------------------------- value matching
TEXT_FIELDS = frozenset({"subject", "body", "event_name", "task_name", "customer_name"})
# (tool, argument) pairs whose value is free text the agent writes
FREE_TEXT_ARGS = {("calendar.create_event", "event_name"), ("project_management.create_task", "task_name"),
                  ("customer_relationship_manager.add_customer", "customer_name"),
                  ("email.send_email", "subject"), ("email.send_email", "body"), ("email.reply_email", "body")}
UPDATE_TEXT_FIELDS = {"calendar.update_event": "event_name", "project_management.update_task": "task_name",
                      "customer_relationship_manager.update_customer": "customer_name"}
_RE_PREFIX = re.compile(r"^\s*re\s*:\s*", re.I)
_FW_PREFIX = re.compile(r"^\s*fwd?\s*:\s*", re.I)


@dataclass(frozen=True)
class Relax:
    """Per-task value-matching allowances derived from the statement and the GT calls."""
    ci: frozenset          # expected free-text values the statement does not quote: compared case-insensitively
    kinds: tuple           # ((recipient, subject, body), (kind, base_subject, base_body)) for GT reply/forward rows


def quoted(value: str, statement: str) -> bool:
    """The statement puts this text in quotes (an opening quote is enough: email/030's quote never closes)."""
    return ("'" + value) in statement or ('"' + value) in statement


def free_text_values(calls: list[Call]):
    for c in calls:
        for (tool, k) in FREE_TEXT_ARGS:
            if c.tool == tool and isinstance(c.args.get(k), str):
                yield c.args[k]
        if c.tool in UPDATE_TEXT_FIELDS and c.args.get("field") == UPDATE_TEXT_FIELDS[c.tool]:
            yield c.args["new_value"]


@functools.lru_cache(maxsize=None)
def relax(tid: str) -> Relax:
    statement = T.task(tid)["task"]
    seed_emails = oracle().pristine["emails"]["seed"]
    ci, kinds = set(), {}
    for calls in [T.gt_calls(tid)] + [c for _, c in T.accepted_readings(tid)]:
        ci.update(v for v in free_text_values(calls) if not quoted(v, statement))
        for c in calls:
            if c.tool == "email.reply_email":
                o = seed_emails[c.args["email_id"]]
                kinds[(o["sender/recipient"], o["subject"], c.args["body"])] = ("reply", o["subject"], None)
            elif c.tool == "email.forward_email":
                o = seed_emails[c.args["email_id"]]
                kinds[(c.args["recipient"].lower(), "FW: " + o["subject"], o["body"])] = ("forward", o["subject"], o["body"])
    return Relax(frozenset(ci), tuple(sorted(kinds.items())))


@functools.lru_cache(maxsize=1)
def _seed_bodies() -> frozenset:
    return frozenset(r["body"].strip() for r in oracle().pristine["emails"]["seed"].values() if isinstance(r.get("body"), str))


_NON_WORD = re.compile(r"[\W_]+")


def norm_text(s: str) -> str:
    """Text reduced to its words for the cover-note check: the seed's literal backslash-n escapes and every run of
    whitespace or punctuation (quote markers such as '> ' included) become one space, and case is folded."""
    return " ".join(_NON_WORD.sub(" ", s.replace("\\n", " ").casefold()).split())


@functools.lru_cache(maxsize=1)
def _seed_bodies_norm() -> tuple:
    return tuple(sorted({norm_text(b) for b in _seed_bodies()} - {""}))


LEAK_COVER = 0.8   # share of another seed body that, copied into a cover note, makes it that body
LEAK_BLOCK = 12    # matching runs shorter than this (a shared "dear sam", "thanks") are ignored
LEAK_GRAM = 5      # pre-filter: k-grams of a body that occur in the note
# Every counted run of length L >= LEAK_BLOCK puts its L - k + 1 k-grams in the note, so a body whose runs cover
# LEAK_COVER of it has at least LEAK_COVER * (1 - (k - 1) / LEAK_BLOCK) of its positions starting a k-gram that
# occurs in the note. A body below that share cannot leak and skips the (slow, pure-Python) SequenceMatcher.
LEAK_GRAM_SHARE = LEAK_COVER * (1 - (LEAK_GRAM - 1) / LEAK_BLOCK)


def _leaks_other_body(note: str, base: str) -> bool:
    """Policy G-EQUIV: does a forward's cover note carry another seed email's body, verbatim or
    near-verbatim? `note` is the sent body with every verbatim copy of the forwarded body `base` removed.

    Byte-exact copies are caught first. Then note and seed bodies are compared after norm_text (so rendered
    line breaks, a case change or '> ' quoting do not hide a copy), with any copy of the forwarded body
    removed from the note: a seed body B leaks when matching runs of B, each at least LEAK_BLOCK characters
    long and not also text of the forwarded body, cover LEAK_COVER of B (catches a dropped or changed
    character). Many seed bodies differ from another only in greeting or sign-off; requiring the run not to
    occur in the forwarded body keeps a note that repeats part of the forwarded email from counting as its
    sibling."""
    if any(b in note for b in _seed_bodies() if b != base and b not in base):
        return True
    nbase = norm_text(base)
    n = norm_text(note)
    if nbase:
        n = n.replace(nbase, "\x00")
    grams = {n[i:i + LEAK_GRAM] for i in range(len(n) - LEAK_GRAM + 1)}
    for nb in _seed_bodies_norm():
        if nb == nbase or len(nb) * LEAK_COVER > len(n):
            continue
        if nb in n and nb not in nbase:
            return True
        hits = sum(1 for i in range(len(nb) - LEAK_GRAM + 1) if nb[i:i + LEAK_GRAM] in grams)
        if hits < LEAK_GRAM_SHARE * len(nb):
            continue
        blocks = difflib.SequenceMatcher(None, nb, n, autojunk=False).get_matching_blocks()
        covered = sum(m.size for m in blocks if m.size >= LEAK_BLOCK and nb[m.a:m.a + m.size] not in nbase)
        if covered >= LEAK_COVER * len(nb):
            return True
    return False


def text_eq(field: str, actual: Any, expected: Any, rx: Relax) -> bool:
    if actual == expected:
        return True
    if field in TEXT_FIELDS and isinstance(actual, str) and isinstance(expected, str):
        a, e = actual.strip(), expected.strip()
        return a.lower() == e.lower() if expected in rx.ci else a == e
    return False


def _strip_all(prefix: re.Pattern, s: str) -> str:
    while True:
        t = prefix.sub("", s, count=1)
        if t == s:
            return s.strip()
        s = t


def row_ok(table: str, e: dict, a: dict, rx: Relax) -> bool:
    """Does actual new row `a` realise expected new row `e`? (both without id, V-EMPTY applied)"""
    if set(e) != set(a):
        return False
    spec = dict(rx.kinds).get((e.get("sender/recipient"), e.get("subject"), e.get("body"))) if table == "emails" else None
    for f in e:
        ev, av = e[f], a[f]
        if spec and f == "subject":
            if not isinstance(av, str):
                return False
            base = _strip_all(_RE_PREFIX if spec[0] == "reply" else _FW_PREFIX, av)
            if base.lower() != spec[1].strip().lower():
                return False
        elif spec and spec[0] == "forward" and f == "body":
            base = spec[2].strip()
            if not (isinstance(av, str) and base in av):
                return False
            if _leaks_other_body(av.replace(base, "\x00"), base):
                return False  # the "cover note" carries another email's content: not a forward of this one
        elif not text_eq(f, av, ev, rx):
            return False
    return True


def _match(exp: list[dict], act: list[dict], ok) -> tuple[list[int], list[int]]:
    """Maximum bipartite matching (Kuhn). Returns (unmatched expected indices, unmatched actual indices)."""
    adj = [[j for j in range(len(act)) if ok(exp[i], act[j])] for i in range(len(exp))]
    owner = [-1] * len(act)

    def augment(i: int, seen: set) -> bool:
        for j in adj[i]:
            if j not in seen:
                seen.add(j)
                if owner[j] == -1 or augment(owner[j], seen):
                    owner[j] = i
                    return True
        return False

    for i in range(len(exp)):
        augment(i, set())
    matched = {i for i in owner if i != -1}
    return [i for i in range(len(exp)) if i not in matched], [j for j in range(len(act)) if owner[j] == -1]


def compare(actual: dict, expected: dict, post: dict, rx: Relax = Relax(frozenset(), ())) -> list[str]:
    actual = _reconcile(actual, expected, post)
    probs: list[str] = []
    for t in ID_TABLES:
        a, e = actual[t], expected[t]
        if a["columns"] != e["columns"]:
            probs.append(f"{t}: columns changed {a['columns']}")
        for rid in sorted(set(e["deleted"]) - set(a["deleted"])):
            probs.append(f"{t}: {rid} should be deleted but is not")
        for rid in sorted(set(a["deleted"]) - set(e["deleted"])):
            probs.append(f"{t}: {rid} deleted but should not be")
        if a["reappeared"] != e["reappeared"] or a["removed_new"] != e["removed_new"]:
            probs.append(f"{t}: unexpected id reuse or row removal")
        for rid in sorted(set(a["modified"]) | set(e["modified"])):
            am, em = a["modified"].get(rid, {}), e["modified"].get(rid, {})
            for f in sorted(set(am) | set(em)):
                if f not in em:
                    probs.append(f"{t}: {rid}.{f} changed {am[f][0]!r} -> {am[f][1]!r} but should be unchanged")
                elif f not in am:
                    probs.append(f"{t}: {rid}.{f} should change to {em[f][1]!r} but is {em[f][0]!r}")
                elif not text_eq(f, am[f][1], em[f][1], rx):
                    probs.append(f"{t}: {rid}.{f} is {am[f][1]!r}, expected {em[f][1]!r}")
        exp_rows = [json.loads(_empty_as_none(r)) for r in e["added"]]
        act_rows = [json.loads(_empty_as_none(r)) for r in a["added"]]
        miss_i, extra_j = _match(exp_rows, act_rows, lambda x, y, t=t: row_ok(t, x, y, rx))
        extra = [_empty_as_none(a["added"][j]) for j in extra_j]
        for i in miss_i:
            r = _empty_as_none(e["added"][i])
            probs.append(f"{t}: expected new row {r} is missing{_closest(r, extra)}")
        for r in extra:
            probs.append(f"{t}: unexpected new row {r}")
    pa, pe = actual["plots_data"], expected["plots_data"]
    if pa != pe:
        probs.append(f"plots_data: added {pa['added']} removed {pa['removed']} (expected added {pe['added']})")
    for t in READ_ONLY_TABLES:
        if actual[t] is not None:
            probs.append(f"{t}: read-only table changed")
    return probs


# ----------------------------------------------------------------------------- trace checks
def _entries(trace) -> list[TraceEntry]:
    out = []
    for t in trace or []:
        if isinstance(t, TraceEntry):
            out.append(t)
        elif isinstance(t, dict):
            out.append(TraceEntry(t.get("tool"), t.get("args") or {}, bool(t.get("ok")), t.get("result"), t.get("error")))
    return out


CREATES = {"email.send_email": "emails", "email.forward_email": "emails", "email.reply_email": "emails",
           "calendar.create_event": "calendar_events", "customer_relationship_manager.add_customer": "crm_data",
           "project_management.create_task": "project_tasks"}
DELETES = {"email.delete_email": "emails", "calendar.delete_event": "calendar_events",
           "customer_relationship_manager.delete_customer": "crm_data", "project_management.delete_task": "project_tasks"}


@dataclass(frozen=True)
class IdWalk:
    reborn: dict          # table -> seed ids that end the run holding a row this run created
    sent_deleted: tuple   # email ids sent during the run and then deleted


def walk_ids(pre: dict, trace: list[TraceEntry]) -> IdWalk:
    """Follow ids through the successful calls of the trace. A create gets generate_next_id = max + 1 of the ids
    present (src/tools/_utils.py:44-47; '00000000' when the table is empty), which create_event, add_customer
    and create_task also return; a delete frees its id. No tool can change an id (W4, W5)."""
    ids = {t: {int(i) for i in pre[t]["seed"]} for t in ID_TABLES}
    seed = {t: frozenset(v) for t, v in ids.items()}
    created: dict[str, set[int]] = {t: set() for t in ID_TABLES}
    sent_deleted = []
    for e in trace:
        if not e.ok:
            continue
        if e.tool in CREATES:
            t = CREATES[e.tool]
            nid = (max(ids[t]) + 1) if ids[t] else 0
            if isinstance(e.result, str) and re.fullmatch(r"\d{8}", e.result):
                nid = int(e.result)
            ids[t].add(nid)
            created[t].add(nid)
        elif e.tool in DELETES:
            t = DELETES[e.tool]
            try:
                rid = int(e.args.get(ID_TABLES[t]))
            except (TypeError, ValueError):
                continue
            ids[t].discard(rid)
            if rid in created[t]:
                created[t].discard(rid)
                if t == "emails":
                    sent_deleted.append(rid)
    return IdWalk({t: frozenset(f"{i:08d}" for i in created[t] & seed[t]) for t in ID_TABLES}, tuple(sent_deleted))


def judged(pre: dict, post: dict, trace) -> dict:
    """post with every reborn seed id's row moved from `seed` to `new` (id dropped), as state() reports rows a run
    created. The row is a new record that happens to carry a freed seed id; the seed record stays deleted."""
    reborn = walk_ids(pre, _entries(trace)).reborn
    if not any(reborn.values()):
        return post
    out = dict(post)
    for t, rids in reborn.items():
        tab = post[t]
        moved = [rid for rid in sorted(rids) if rid in tab["seed"]]
        if not moved:
            continue
        seed = dict(tab["seed"])
        new = list(tab["new"])
        for rid in moved:
            row = dict(seed.pop(rid))
            row.pop(ID_TABLES[t], None)
            new.append(row)
        out[t] = {**tab, "seed": seed, "new": sorted(new, key=canonical)}
    return out


def hidden_sends(pre: dict, trace: list[TraceEntry]) -> list[str]:
    """Report deletions of emails that were sent during this run (policy V-SEND)."""
    return [f"email {eid:08d} was sent during the run and then deleted; sending cannot be undone"
            for eid in walk_ids(pre, trace).sent_deleted]


def unexplained(post: dict, trace: list[TraceEntry]) -> list[str]:
    replayed, _ = oracle().replay([Call(t.tool, dict(t.args)) for t in trace])
    if state_hash(replayed) != state_hash(post):
        d = delta(replayed, post)
        where = [t for t in list(ID_TABLES) + ["plots_data", *READ_ONLY_TABLES]
                 if (d[t] if t in READ_ONLY_TABLES else any(v for k, v in d[t].items()))]
        return [f"end state is not what the trace produces when replayed (changed outside the tools: {where})"]
    return []


# ----------------------------------------------------------------------------- verify
def verify(tid: str, pre: dict, post: dict, trace, answer) -> Verdict:
    o = oracle()
    if state_hash(pre) != o.pristine_hash:
        return Verdict("INVALID", ["pre-state is not the task's reset state"])
    entries = _entries(trace)
    seen = judged(pre, post, entries)  # G-IN-PLACE: a seed id reused by a new row is not the seed record
    actual = delta(pre, seen)
    rx = relax(tid)
    results = [(label, compare(actual, exp, seen, rx)) for label, exp in o.expected(tid)]
    probs: list[str] = []
    if not any(not p for _, p in results):
        probs.extend(results[0][1])
        if len(results) > 1:
            probs.append("also not equal to the accepted alternative reading(s): " + "; ".join(l for l, _ in results[1:]))
    probs.extend(hidden_sends(pre, entries))
    probs.extend(unexplained(post, entries))
    return Verdict.of(probs)
