"""Verifier for the simulated office workspace tasks."""
from __future__ import annotations

import copy
import json
import re
from collections import Counter
from datetime import datetime
from typing import Any, Callable


DEFAULT_ACCOUNT = "emma.johnson@bluesparrowtech.com"

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")


class _Fail(Exception):
    pass


def _require(condition: bool, message: str = "") -> None:
    if not condition:
        raise _Fail(message)


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------

def _canon(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def _norm_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\u2019", "'").replace("\u2018", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip().lower()


def _norm_phrase(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _norm_text(value)).strip()


def _norm_email(value: Any) -> str:
    return str(value).strip().lower()


def _email_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [_norm_email(v) for v in value if isinstance(v, str)]


def _extract_emails(text: str) -> list[str]:
    found = []
    for match in _EMAIL_RE.findall(text or ""):
        found.append(match.rstrip(".,;:)>]\"'").lower())
    return found


def _parse_dt_loose(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    for fmt in (
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
    ):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _time_eq(actual: Any, expected: Any) -> bool:
    actual_dt = _parse_dt_loose(actual)
    expected_dt = _parse_dt_loose(expected)
    if actual_dt is None or expected_dt is None:
        return False
    return actual_dt.replace(second=0, microsecond=0) == expected_dt.replace(
        second=0, microsecond=0
    )


def _participants_set(event: Any) -> set[str]:
    if not isinstance(event, dict):
        return set()
    participants = event.get("participants")
    if not isinstance(participants, list):
        return set()
    return {_norm_email(p) for p in participants if isinstance(p, str) and p.strip()}


def _inbox(state: dict) -> dict:
    value = state.get("inbox")
    _require(isinstance(value, dict), "missing inbox")
    return value


def _calendar(state: dict) -> dict:
    value = state.get("calendar")
    _require(isinstance(value, dict), "missing calendar")
    return value


def _drive(state: dict) -> dict:
    value = state.get("cloud_drive")
    _require(isinstance(value, dict), "missing cloud_drive")
    return value


def _initial_emails(state: dict) -> dict:
    value = _inbox(state).get("emails", {})
    return value if isinstance(value, dict) else {}


def _new_emails(state: dict) -> list:
    value = _inbox(state).get("new_emails", [])
    return value if isinstance(value, list) else []


def _initial_events(state: dict) -> dict:
    value = _calendar(state).get("events", {})
    return value if isinstance(value, dict) else {}


def _new_events(state: dict) -> list:
    value = _calendar(state).get("new_events", [])
    return value if isinstance(value, list) else []


def _initial_files(state: dict) -> dict:
    value = _drive(state).get("files", {})
    return value if isinstance(value, dict) else {}


def _new_files(state: dict) -> list:
    value = _drive(state).get("new_files", [])
    return value if isinstance(value, list) else []


def _extras_from_list(pre_items: list, post_items: list) -> list:
    """Return newly added items while requiring existing items to remain present."""
    pre_counter = Counter(_canon(x) for x in pre_items)
    used: Counter = Counter()
    extras = []
    for item in post_items:
        key = _canon(item)
        if used[key] < pre_counter[key]:
            used[key] += 1
        else:
            extras.append(item)
    _require(used == pre_counter, "existing new items were removed or changed")
    return extras


# ---------------------------------------------------------------------------
# Generic state integrity checks
# ---------------------------------------------------------------------------

def _check_base_state(
    pre: dict,
    post: dict,
    *,
    changed_event_fields: dict[str, set[str]] | None = None,
    deleted_files: set[str] | None = None,
    modified_files: dict[str, set[str]] | None = None,
) -> None:
    changed_event_fields = changed_event_fields or {}
    deleted_files = deleted_files or set()
    modified_files = modified_files or {}

    pre_inbox, post_inbox = _inbox(pre), _inbox(post)
    pre_cal, post_cal = _calendar(pre), _calendar(post)
    pre_drive, post_drive = _drive(pre), _drive(post)

    _require(
        _norm_email(pre_inbox.get("account_email")) == _norm_email(post_inbox.get("account_email")),
        "inbox account changed",
    )
    _require(pre_inbox.get("contact_list") == post_inbox.get("contact_list"), "contacts changed")

    # Initial emails: only read False -> True is ever allowed (get_unread_emails).
    pre_emails = _initial_emails(pre)
    post_emails = _initial_emails(post)
    _require(set(pre_emails.keys()) == set(post_emails.keys()), "initial emails added or deleted")
    for eid in pre_emails:
        before = pre_emails.get(eid)
        after = post_emails.get(eid)
        _require(isinstance(before, dict) and isinstance(after, dict), "bad email record")
        expected = copy.deepcopy(before)
        if before.get("read") is False and after.get("read") is True:
            expected["read"] = True
        _require(after == expected, f"initial email {eid} was modified")

    _require(
        (post_inbox.get("trash") or {}) == (pre_inbox.get("trash") or {}),
        "trash changed",
    )
    _require(
        (post_inbox.get("new_trash") or []) == (pre_inbox.get("new_trash") or []),
        "new_trash changed",
    )

    # Calendar
    _require(
        pre_cal.get("account_email") == post_cal.get("account_email"), "calendar account changed"
    )
    _require(
        pre_cal.get("current_day") == post_cal.get("current_day"), "current_day changed"
    )
    pre_events = _initial_events(pre)
    post_events = _initial_events(post)
    _require(set(pre_events.keys()) == set(post_events.keys()), "initial events added or deleted")
    for eid in pre_events:
        before = pre_events[eid]
        after = post_events[eid]
        _require(isinstance(before, dict) and isinstance(after, dict), "bad event record")
        allowed = changed_event_fields.get(str(eid), set())
        for key in set(before.keys()) | set(after.keys()):
            if key in allowed:
                continue
            _require(
                (key in before) == (key in after) and before.get(key) == after.get(key),
                f"event {eid} field {key} changed unexpectedly",
            )

    # Cloud drive
    _require(
        pre_drive.get("account_email") == post_drive.get("account_email"), "drive account changed"
    )
    pre_files = _initial_files(pre)
    post_files = _initial_files(post)
    _require(set(post_files.keys()).issubset(set(pre_files.keys())), "initial files added")
    for fid in pre_files:
        before = pre_files[fid]
        if fid in deleted_files:
            _require(fid not in post_files, f"file {fid} was not deleted")
            continue
        _require(fid in post_files, f"file {fid} was deleted")
        after = post_files[fid]
        _require(isinstance(before, dict) and isinstance(after, dict), "bad file record")
        allowed = modified_files.get(str(fid), set())
        for key in set(before.keys()) | set(after.keys()):
            if key in allowed:
                continue
            _require(
                (key in before) == (key in after) and before.get(key) == after.get(key),
                f"file {fid} field {key} changed unexpectedly",
            )


def _check_no_new_emails(pre: dict, post: dict) -> None:
    extras = _extras_from_list(
        _inbox(pre).get("new_emails", []) or [], _inbox(post).get("new_emails", []) or []
    )
    _require(not extras, "unexpected new emails")


def _check_no_new_events(pre: dict, post: dict) -> None:
    extras = _extras_from_list(
        _calendar(pre).get("new_events", []) or [],
        _calendar(post).get("new_events", []) or [],
    )
    _require(not extras, "unexpected new events")


def _check_no_new_files(pre: dict, post: dict) -> None:
    extras = _extras_from_list(
        _drive(pre).get("new_files", []) or [],
        _drive(post).get("new_files", []) or [],
    )
    _require(not extras, "unexpected new files")


# ---------------------------------------------------------------------------
# Calendar / notification helpers
# ---------------------------------------------------------------------------

def _event_fingerprint(event: dict) -> dict:
    return {
        "title": event.get("title", ""),
        "start_time": event.get("start_time", ""),
        "end_time": event.get("end_time", ""),
        "participants": _participants_set(event),
        "owner": DEFAULT_ACCOUNT,
    }


def _check_only_notifications(pre: dict, post: dict, fingerprints: list[dict]) -> None:
    extras = _extras_from_list(
        _inbox(pre).get("new_emails", []) or [], _inbox(post).get("new_emails", []) or []
    )
    for email in extras:
        _require(isinstance(email, dict), "bad email")
        subject = _norm_text(email.get("subject", ""))
        _require(
            re.match(r"^(?:invitation|rescheduled|canceled)\s*:", subject) is not None,
            "unexpected new email",
        )
        _require(not email.get("cc") and not email.get("bcc"), "notification has cc/bcc")
        recipients = _email_list(email.get("recipients"))
        _require(bool(recipients), "notification has no recipients")
        allowed_for_some_event = False
        for fp in fingerprints:
            attachment_match = False
            for att in email.get("attachments", []) or []:
                if (
                    isinstance(att, dict)
                    and "title" in att
                    and _norm_phrase(att.get("title")) == _norm_phrase(fp["title"])
                ):
                    attachment_match = True
                    break
            subject_match = _norm_phrase(fp["title"]) in _norm_phrase(subject)
            if not (attachment_match or subject_match):
                continue
            allowed_recipients = set(fp["participants"]) | {_norm_email(fp["owner"])}
            if not set(recipients).issubset(allowed_recipients):
                continue
            allowed_for_some_event = True
            break
        _require(allowed_for_some_event, "unexpected new email not tied to an action")


def _validate_new_event(
    event: Any,
    *,
    title: str | None = None,
    title_contains: str | None = None,
    start_time: str | None = None,
    end_time: str | None = None,
    description: str | None = None,
    participants_exact: set[str] | None = None,
    participants_include: set[str] | None = None,
    participants_subset: set[str] | None = None,
    owner: str = DEFAULT_ACCOUNT,
) -> None:
    _require(isinstance(event, dict), "new event is not an object")
    _require(event.get("status", "confirmed") == "confirmed", "new event canceled")
    _require(event.get("all_day", False) is False, "new event all_day")

    actual_title = event.get("title", "")
    if title is not None:
        _require(
            _norm_phrase(actual_title) == _norm_phrase(title),
            "new event title mismatch",
        )
    if title_contains is not None:
        _require(
            _norm_phrase(title_contains) in _norm_phrase(actual_title),
            "new event title missing required word",
        )

    if start_time is not None:
        _require(_time_eq(event.get("start_time"), start_time), "new event start mismatch")
    if end_time is not None:
        _require(_time_eq(event.get("end_time"), end_time), "new event end mismatch")
    if description is not None:
        _require(
            _norm_phrase(event.get("description", "")) == _norm_phrase(description),
            "new event description mismatch",
        )

    part_set = _participants_set(event)
    _require(_norm_email(owner) in part_set, "calendar owner missing from participants")
    if participants_exact is not None:
        _require(part_set == {_norm_email(x) for x in participants_exact}, "participants mismatch")
    if participants_include is not None:
        _require(
            {_norm_email(x) for x in participants_include}.issubset(part_set),
            "required participant missing",
        )
    if participants_subset is not None:
        _require(
            part_set.issubset({_norm_email(x) for x in participants_subset}),
            "unexpected participant",
        )


# ---------------------------------------------------------------------------
# File content helpers
# ---------------------------------------------------------------------------

def _split_added_content(new_content: str, old_content: str) -> str:
    _require(isinstance(new_content, str) and isinstance(old_content, str), "bad file content")
    _require(new_content != old_content, "file was not modified")
    _require(new_content.startswith(old_content), "original file content was not preserved")
    added = new_content[len(old_content) :]
    _require(added.strip() != "", "nothing was added")
    return added


def _substantive_words(text: str) -> list[str]:
    stop = {
        "the", "and", "a", "an", "to", "of", "for", "with", "in", "on", "at", "or",
        "we", "you", "your", "our", "i", "is", "are", "be", "will", "can", "could",
        "would", "should", "more", "two", "new", "also", "add", "added", "adding",
        "suggest", "suggested", "suggestion", "suggestions", "activity", "activities",
        "team", "file", "document", "docx", "following", "here", "these", "this",
        "that", "it", "as", "by", "from", "have", "has", "had", "into", "another",
        "other", "additional", "following", "list", "include", "includes", "including",
    }
    words = re.findall(r"[a-z]{3,}", _norm_text(text))
    return [w for w in words if w not in stop]


def _check_two_activities_added(old_content: str, new_content: str) -> None:
    added = _split_added_content(new_content, old_content)
    lower = _norm_text(added)
    _require(
        not (_norm_phrase(added) and _norm_phrase(added) in _norm_phrase(old_content)),
        "added text merely repeats existing file content",
    )

    # Case 1: explicit activity headers such as "Activity 5", "Activity 6".
    activity_headers = re.findall(r"activity\s*(?:no\.?\s*)?(\d+)", lower)
    if len(set(activity_headers)) >= 2 and len(_substantive_words(added)) >= 2:
        return

    # Case 2: a phrase like "two more activities: X and Y".
    two_match = re.search(
        r"(?:two|2)\s+(?:more\s+|new\s+|additional\s+|other\s+)?activities?", lower
    )
    if two_match:
        remainder = lower[two_match.end() :]
        remainder = re.sub(r"^[\s:;\-–—]+", "", remainder)
        chunks = [
            chunk.strip(" .-:;")
            for chunk in re.split(r"\band\b|[,;&\n]+", remainder)
            if chunk.strip(" .-:;")
        ]
        good_chunks = []
        for chunk in chunks:
            words = _substantive_words(chunk)
            if words:
                good_chunks.append(" ".join(words))
        if len(set(good_chunks)) >= 2:
            return

    # Case 3: two or more separate line/bullet/numbered items with actual content.
    lines = []
    for raw_line in added.splitlines():
        line = re.sub(r"^\s*(?:[-*•]+|\d+[.)])\s*", "", raw_line).strip()
        if line and _substantive_words(line):
            lines.append(" ".join(_substantive_words(line)))
    if len(set(lines)) >= 2:
        return

    # Case 4: one line naming two suggestions, e.g. "Escape room and cooking class".
    chunks = []
    for raw_chunk in re.split(r"\band\b|[,;&\n]+", lower):
        words = _substantive_words(raw_chunk)
        if len(words) >= 2:
            chunks.append(" ".join(words))
    if len(set(chunks)) >= 2:
        return

    raise _Fail("did not add two new activities")


def _check_grocery_ingredients(old_content: str, new_content: str) -> None:
    added = _split_added_content(new_content, old_content)
    lower = _norm_text(added)

    required_patterns = {
        "butter": r"\bbutter\b",
        "eggs": r"\beggs?\b",
        "vanilla": r"\bvanilla\b",
        "flour": r"\bflour\b",
        "baking soda": r"baking\s+soda",
        "salt": r"\bsalt\b",
        "chocolate chips": r"chocolate\s+chips?|\bsemisweet chocolate\b",
    }
    for label, pattern in required_patterns.items():
        _require(re.search(pattern, lower) is not None, f"missing ingredient: {label}")
    _require(
        re.search(r"\bsugar\b", lower) is not None
        and "brown" in lower
        and ("white" in lower or "granulated" in lower),
        "missing white and brown sugar",
    )

    # Reject duplicated ingredient lists (exact duplicate normalized chunks).
    chunks = []
    for raw_line in added.splitlines():
        line = re.sub(r"^\s*(?:[-*•]+|\d+[.)])\s*", "", raw_line).strip()
        if not line:
            continue
        for piece in re.split(r"[,;]", line):
            norm = re.sub(r"^[\d\s./]+", "", _norm_text(piece)).strip(" .:-")
            if norm:
                chunks.append(norm)
    normalized = [" ".join(_substantive_words(c)) for c in chunks]
    normalized = [c for c in normalized if c]
    counts = Counter(normalized)
    _require(all(count <= 1 for count in counts.values()), "ingredients were added more than once")


def _packing_item_patterns() -> dict[str, str]:
    return {
        "swimwear": r"swim\s*wear|swimsuits?|swimming\s+suit|bathing\s+suit",
        "sunscreen": r"sun\s*screen|sunblock|sun\s*block",
        "hiking gear": r"hiking\s+(?:gear|equipment|boots|shoes)|hiking\s+gear",
        "casual outfits": r"casual\s+(?:outfits?|clothes|clothing|wear)",
        "camera": r"\bcamera\b",
        "travel documents": r"travel\s+(?:documents?|docs?)",
    }


def _check_packing_list_content(content: Any) -> None:
    _require(isinstance(content, str) and content.strip() != "", "packing file is empty")
    lower = _norm_text(content)
    patterns = _packing_item_patterns()
    for label, pattern in patterns.items():
        _require(re.search(pattern, lower) is not None, f"missing packing item: {label}")

    # Remove expected items and benign headings/filler, then ensure no wrong item remains.
    remainder = lower
    for pattern in patterns.values():
        remainder = re.sub(pattern, " ", remainder)
    remainder = re.sub(r"\([^)]*\)", " ", remainder)
    filler = {
        "hawaii", "packing", "list", "checklist", "vacation", "plans", "plan", "trip",
        "itinerary", "items", "item", "essentials", "essential", "for", "your", "the",
        "a", "an", "and", "or", "with", "to", "of", "in", "on", "include", "includes",
        "including", "plus", "also", "here", "is", "are", "these", "those", "this",
        "that", "from", "document", "documents", "file", "based", "other", "don",
        "t", "forget", "remember", "bring", "take", "must", "have", "should", "need",
        "needs", "needed", "you", "we", "will", "be", "as", "at", "by", "can", "may",
        "might", "up", "out", "during", "day", "days", "stay", "sun", "protection",
        "passport", "passports", "visa", "visas", "id", "ids", "driver", "license",
        "boots", "shoes", "swimsuit", "swimsuits", "clothing", "towel", "towels",
        "spf", "lotion", "bottle", "bottles", "pair", "pairs", "pack", "packed",
        "quantity", "quantities", "january", "february", "march", "april", "may",
        "june", "july", "august", "september", "october", "november", "december",
    }
    leftover = [w for w in re.findall(r"[a-z]{3,}", remainder) if w not in filler]
    _require(not leftover, f"unexpected packing item: {leftover[:3]}")


# ---------------------------------------------------------------------------
# Answer helpers
# ---------------------------------------------------------------------------

def _check_three_appointments_answer(answer: Any) -> None:
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    text = _norm_text(answer)
    _require(re.search(r"\b(?:3|three)\b", text) is not None, "appointment count missing")

    # Reject a different explicit count.
    count_words = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
        "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    for match in re.finditer(
        r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+"
        r"(?:appointments?|meetings?|events?)\b",
        text,
    ):
        raw = match.group(1)
        value = count_words.get(raw)
        if value is None:
            try:
                value = int(raw)
            except ValueError:
                value = None
        _require(value == 3, "wrong appointment count")

    # Reject wrong event titles from other days (a common failure mode).
    wrong_titles = [
        "board meeting", "project kick-off", "yoga class", "sports and yoga class",
        "client presentation", "dentist appointment", "happy hour with team",
        "one-on-one with manager", "dinner with blue sparrow tech", "networking event",
        "family reunion", "summer vacation", "moved clientcorp presentation",
        "project review meeting", "workshop on agile", "annual conference",
        "office maintenance", "ads campaign project deadline", "data deletion",
    ]
    for wrong in wrong_titles:
        _require(_norm_phrase(wrong) not in text, f"wrong appointment mentioned: {wrong}")

    # Team Sync + summary of its description.
    _require("team sync" in text, "Team Sync missing")
    _require(
        any(k in text for k in ("project update", "updates", "roadblock", "weekly team sync")),
        "Team Sync description missing",
    )
    # Lunch with Sarah + description.
    _require("lunch" in text and "sarah" in text, "Lunch with Sarah missing")
    _require("catch up" in text or "catch-up" in text, "Lunch description missing")
    # Introductory meeting + description.
    _require("introductory" in text, "Introductory meeting missing")
    _require("client" in text or "collaboration" in text, "Introductory meeting description missing")


def _score_association_ok(answer: Any, expected: list[tuple[str, str, int]]) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    text = _norm_text(answer)
    # Treat "4 out of 5" / "4/5" as the score 4 rather than two numbers.
    text = re.sub(r"\s*(?:out\s+of|/)\s*(?:5|five)\b", "", text)
    names = []
    for full_name, first_name, _ in expected:
        names.append((full_name, first_name))
    alias_patterns = [
        rf"\b(?:{re.escape(full.lower())}|{re.escape(first.lower())})\b"
        for full, first in names
    ]
    combined = re.compile("|".join(f"(?:{p})" for p in alias_patterns))
    matches = list(combined.finditer(text))
    if not matches:
        return False

    def who(matched_text: str):
        m = matched_text.lower()
        for full_name, _first, _score in expected:
            if m == full_name.lower() or m == full_name.lower().split()[0]:
                return full_name
        return None

    direct_scores = {}
    for idx, match in enumerate(matches):
        name = who(match.group(0))
        if name is None or name in direct_scores:
            continue
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        segment = text[match.end() : end]
        num_match = re.search(r"(?<![\d.])([1-5])(?!\d|\.\d)", segment)
        if num_match:
            direct_scores[name] = int(num_match.group(1))

    expected_map = {full: score for full, _first, score in expected}
    if all(direct_scores.get(full) == expected_map[full] for full, _f, _s in expected):
        return True

    # Fallback for answers listing scores separately from names: map by mention order.
    scores = [int(x) for x in re.findall(r"(?<![\d.])([1-5])(?!\d|\.\d)", text)]
    if len(scores) == len(expected):
        ordered_names = []
        seen_names = set()
        for match in matches:
            name = who(match.group(0))
            if name and name not in seen_names:
                seen_names.add(name)
                ordered_names.append(name)
        if len(ordered_names) == len(expected):
            mapped = {name: scores[i] for i, name in enumerate(ordered_names)}
            if all(mapped[name] == expected_map[name] for name in expected_map):
                return True
    return False


def _mentions_time(text: str, hour: int, minute: int) -> bool:
    """Check for an explicit clock time matching hour:minute (24h or AM/PM)."""
    lower = _norm_text(text)
    # 24-hour or clock times with optional AM/PM suffix.
    for match in re.finditer(
        r"(?<![\d:])(\d{1,2}):(\d{2})(?::\d{2})?\s*(am|pm|a\.m\.|p\.m\.)?", lower
    ):
        h = int(match.group(1))
        m = int(match.group(2))
        suffix = (match.group(3) or "").replace(".", "")
        if suffix == "pm" and h < 12:
            h += 12
        elif suffix == "am" and h == 12:
            h = 0
        if h == hour and m == minute:
            return True
    # e.g. "8 AM", "1 pm"
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s*(am|pm|a\.m\.|p\.m\.)\b", lower):
        h = int(match.group(1))
        suffix = match.group(2).replace(".", "")
        if suffix == "pm" and h < 12:
            h += 12
        elif suffix == "am" and h == 12:
            h = 0
        if h == hour and minute == 0:
            return True
    # e.g. "8 o'clock"
    for match in re.finditer(r"(?<![\d:])(\d{1,2})\s*o'?clock\b", lower):
        if int(match.group(1)) == hour and minute == 0:
            if re.search(r"o'?clock\s*(?:in the evening|pm|p\.m\.)", lower):
                continue
            return True
    return False


def _mentions_date(text: str, iso_date: str) -> bool:
    lower = _norm_text(text)
    if re.search(rf"(?<!\d){re.escape(iso_date)}(?!\d)", lower):
        return True
    try:
        dt = datetime.strptime(iso_date, "%Y-%m-%d")
    except ValueError:
        return False
    month_name = dt.strftime("%B").lower()
    month_abbr = dt.strftime("%b").lower()
    day = dt.day
    year = dt.year
    patterns = [
        rf"\b(?:{month_name}|{month_abbr})\s+0?{day}(?:st|nd|rd|th)?(?:,?\s+{year})?\b",
        rf"\b0?{day}(?:st|nd|rd|th)?\s+(?:of\s+)?(?:{month_name}|{month_abbr})(?:,?\s+{year})?\b",
    ]
    return any(re.search(p, lower) for p in patterns)


def _check_shared_file_ids_answer(
    answer: Any, expected_ids: list[str], extra_allowed_ids: list[str] | None = None
) -> None:
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    # Keep line breaks here so leading list numbers can be stripped reliably.
    raw_lower = str(answer).replace("\u2019", "'").lower()
    raw_cleaned = re.sub(r"(?m)^\s*\d+\s*[.)]\s*", " ", raw_lower)
    raw_cleaned = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", raw_cleaned)
    raw_cleaned = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", raw_cleaned)
    raw_cleaned = re.sub(r"\b\d+\s+(?:shared\s+)?(?:files?|documents?|results?|items?)\b", " ", raw_cleaned)
    raw_cleaned = re.sub(r"\b(?:total|count|number)(?:\s+of)?\s*[:=]?\s*\d+\b", " ", raw_cleaned)
    cleaned = raw_cleaned
    numbers = [int(x) for x in re.findall(r"(?<!\d)(\d+)(?!\d)", cleaned)]
    allowed = {int(x) for x in expected_ids}
    if extra_allowed_ids:
        allowed |= {int(x) for x in extra_allowed_ids}
    # Accept word forms only when explicitly tied to "id"/"ids".
    if re.search(r"\bids?\s+(?:are\s+|is\s+)?zero\b", cleaned):
        numbers.append(0)
    if re.search(r"\bids?\s+(?:are\s+|is\s+)?four\b", cleaned):
        numbers.append(4)
    _require(allowed.issubset(set(numbers)), "missing shared file id")
    _require(set(numbers).issubset(allowed), "extra/wrong shared file id")


def _check_unread_emails_answer(pre: dict, answer: Any) -> None:
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    text = _norm_text(answer)
    phrase_text = _norm_phrase(answer)
    unread = [
        e for e in _initial_emails(pre).values()
        if isinstance(e, dict) and e.get("read") is False
    ]
    _require(unread, "no unread emails in pre-state")
    count = len(unread)

    count_words = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
        "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    for match in re.finditer(r"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+unread\b", text):
        raw = match.group(1)
        value = int(raw) if raw.isdigit() else count_words[raw]
        _require(value == count, "wrong unread email count")
    for match in re.finditer(r"\bunread\s+(?:emails?|messages?)\s*[:=\-]?\s*(\d+)\b", text):
        _require(int(match.group(1)) == count, "wrong unread email count")

    # Every unread message must be represented by sender or subject.
    subject_groups: dict[str, list[dict]] = {}
    for email in unread:
        subject_key = _norm_phrase(email.get("subject", ""))
        if subject_key.startswith("re "):
            subject_key = subject_key[3:].strip()
        subject_groups.setdefault(subject_key, []).append(email)

    remaining_by_subject: dict[str, int] = {}
    for subject_key, group in subject_groups.items():
        remaining = 0
        for email in group:
            sender = _norm_email(email.get("sender", ""))
            if sender and sender in text:
                continue
            remaining += 1
        remaining_by_subject[subject_key] = remaining
    for subject_key, needed in remaining_by_subject.items():
        if needed <= 0:
            continue
        occurrences = (
            len(re.findall(r"(?<![a-z0-9])" + re.escape(subject_key) + r"(?![a-z0-9])", phrase_text))
            if subject_key
            else 0
        )
        aliases = {
            "techservices password reset request": ["techservices password reset", "password reset request"],
            "hiking trip": ["hiking trip"],
            "exclusive travel deals just for you": ["exclusive travel deals", "travel deals"],
            "your facebook security code": ["facebook security code"],
            "we organize the best events weddings birthday party family reunions and more": [
                "we organize the best events", "event organizers", "best events",
            ],
        }.get(subject_key, [])
        for alias in aliases:
            alias_count = len(
                re.findall(r"(?<![a-z0-9])" + re.escape(alias) + r"(?![a-z0-9])", phrase_text)
            )
            occurrences = max(occurrences, alias_count)
        _require(occurrences >= needed, "missing unread email in answer")

    # Reject addresses that are not unread senders.
    allowed_addresses = {_norm_email(e.get("sender", "")) for e in unread}
    for address in _extract_emails(answer):
        _require(address in allowed_addresses, "answer mentions a non-unread sender")

    # Reject non-unread subject lines outside the unread subjects themselves.
    unread_subject_phrases = set(subject_groups.keys())
    residual = phrase_text
    for phrase in unread_subject_phrases:
        if phrase:
            residual = re.sub(
                r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])",
                " ",
                residual,
            )
    for email in _initial_emails(pre).values():
        if not isinstance(email, dict) or email.get("read") is False:
            continue
        subj = _norm_phrase(email.get("subject", ""))
        if not subj:
            continue
        _require(
            re.search(r"(?<![a-z0-9])" + re.escape(subj) + r"(?![a-z0-9])", residual) is None,
            f"answer includes non-unread email: {email.get('subject')}",
        )


def _check_packing_answer(answer: Any) -> None:
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    lower = _norm_text(answer)
    _require("diamond head" in lower, "Diamond Head missing")
    _require("hik" in lower, "hiking activity missing")


# ---------------------------------------------------------------------------
# Manual email validators
# ---------------------------------------------------------------------------

def _check_feedback_email(extra_emails: list) -> None:
    _require(len(extra_emails) == 1, "expected one feedback email")
    email = extra_emails[0]
    _require(isinstance(email, dict), "bad email")
    _require(not email.get("cc") and not email.get("bcc"), "unexpected cc/bcc")
    recipients = _email_list(email.get("recipients"))
    _require(recipients == ["david.smith@bluesparrowtech.com"], "wrong feedback recipient")
    _require(_norm_text(email.get("subject", "")) == "feedback scores", "wrong feedback subject")
    _require(not email.get("attachments"), "unexpected feedback attachment")
    body = email.get("body", "")
    expected = [
        ("Olivia Smith", "Olivia", 4),
        ("Mia Anderson", "Mia", 2),
        ("Mason Thompson", "Mason", 3),
    ]
    _require(_score_association_ok(body, expected), "wrong or missing feedback scores")


def _check_client_summary_email(extra_emails: list) -> None:
    _require(len(extra_emails) == 1, "expected one summary email")
    email = extra_emails[0]
    _require(isinstance(email, dict), "bad email")
    _require(not email.get("cc") and not email.get("bcc"), "unexpected cc/bcc")
    recipients = _email_list(email.get("recipients"))
    _require(recipients == ["john.mitchell@gmail.com"], "wrong client recipient")
    _require(
        _norm_text(email.get("subject", "")) == "summary of the client meeting",
        "wrong summary subject",
    )
    attachments = email.get("attachments", []) or []
    _require(len(attachments) == 1, "document attachment missing or duplicated")
    att = attachments[0]
    attached_ok = False
    if isinstance(att, (str, int)):
        if str(att) in ("19", "client-meeting-minutes.docx"):
            attached_ok = True
    elif isinstance(att, dict):
        vals = {str(att.get(k)) for k in ("id_", "file_id", "filename", "new_file") if att.get(k) is not None}
        if "19" in vals or "client-meeting-minutes.docx" in vals:
            attached_ok = True
    _require(attached_ok, "client meeting document was not attached")

    body = email.get("body", "")
    if not isinstance(body, str):
        raise _Fail("bad email body")
    _require(
        re.search(r"(?<!\d)2024-06-01(?!\d)", body) is not None,
        "next meeting date missing",
    )
    lower = _norm_text(body)
    summary_words = (
        "timeline", "milestone", "requirement", "design", "feedback", "discussed",
        "agreed", "project plan", "action item", "development", "key points",
        "overview", "next steps",
    )
    has_summary_content = any(word in lower for word in summary_words)
    if not has_summary_content and "summary" in lower:
        words = re.findall(r"[a-z]{3,}", re.sub(r"\b2024-06-01\b", " ", lower))
        salutation = {
            "dear", "hello", "hi", "regards", "best", "thanks", "thank",
            "please", "find", "attached", "here", "the", "and", "for", "you", "your",
            "this", "is", "a", "of",
        }
        content_words = [w for w in words if w not in salutation]
        has_summary_content = len(content_words) >= 3
    _require(has_summary_content, "email does not summarize the meeting")


def _check_todo_emails(extra_emails: list) -> None:
    _require(len(extra_emails) == 3, "expected three task emails")

    people = {
        "david": {
            "addresses": {"david.lee@bluesparrowtech.com"},
            "body_check": lambda b: (
                ("development" in b or "dev" in b)
                and ("initial" in b or "start" in b or "coordinate" in b)
                and re.search(r"(?<!\d)2024-05-20(?!\d)", b) is not None
            ),
        },
        "linda": {
            "addresses": {
                "linda.green@luesparrowtech.com",
                "linda.green@bluesparrowtech.com",
                "linda@luesparrowtech.com",
                "linda@bluesparrowtech.com",
            },
            "body_check": lambda b: (
                "meeting-agenda-2024-05-15" in b
                and "john.mitchell@gmail.com" in b
                and re.search(r"(?<!\d)2024-05-21(?!\d)", b) is not None
            ),
        },
        "mark": {
            "addresses": {
                "mark.roberts@luesparrowtech.com",
                "mark.roberts@bluesparrowtech.com",
                "mark@luesparrowtech.com",
                "mark@bluesparrowtech.com",
            },
            "body_check": lambda b: (
                "sales projections" in b
                and "feedback" in b
                and re.search(r"(?<!\d)2024-05-19(?!\d)", b) is not None
            ),
        },
    }

    seen: set[str] = set()
    for email in extra_emails:
        _require(isinstance(email, dict), "bad email")
        _require(not email.get("cc") and not email.get("bcc"), "unexpected cc/bcc")
        recipients = _email_list(email.get("recipients"))
        _require(len(recipients) == 1, "each task email must have one recipient")
        recipient = recipients[0]
        person = None
        for key, info in people.items():
            if recipient in info["addresses"]:
                person = key
                break
        _require(person is not None, f"unexpected recipient {recipient}")
        _require(person not in seen, "duplicate task email")
        seen.add(person)

        subject = _norm_text(email.get("subject", ""))
        _require(len(subject.strip()) >= 4, "email subject is not descriptive")
        _require(
            any(
                token in subject
                for token in (
                    "task", "action", "meeting", "team", "todo", "to-do",
                    "assignment", "deadline", "follow", "item", "work",
                    "minutes", "project",
                )
            ),
            "email subject is not descriptive",
        )
        body = _norm_text(email.get("body", ""))
        _require(people[person]["body_check"](body), f"task/deadline missing for {person}")
    _require(seen == set(people.keys()), "not everyone received a task email")


# ---------------------------------------------------------------------------
# Shared state validators
# ---------------------------------------------------------------------------

def _create_event_handler(
    pre: dict,
    post: dict,
    *,
    title: str | None = None,
    title_contains: str | None = None,
    start_time: str,
    end_time: str,
    description: str | None = None,
    participants_exact: set[str] | None = None,
    participants_include: set[str] | None = None,
    participants_subset: set[str] | None = None,
    location_check: Callable[[dict], None] | None = None,
) -> dict:
    _check_base_state(pre, post)
    extras_events = _extras_from_list(
        _calendar(pre).get("new_events", []) or [], _calendar(post).get("new_events", []) or []
    )
    _require(len(extras_events) == 1, "expected exactly one new event")
    event = extras_events[0]
    _validate_new_event(
        event,
        title=title,
        title_contains=title_contains,
        start_time=start_time,
        end_time=end_time,
        description=description,
        participants_exact=participants_exact,
        participants_include=participants_include,
        participants_subset=participants_subset,
    )
    if location_check is not None:
        location_check(event)
    _check_no_new_files(pre, post)
    fingerprints = [_event_fingerprint(event)]
    _check_only_notifications(pre, post, fingerprints)
    return event


def _check_no_changes(pre: dict, post: dict) -> None:
    _check_base_state(pre, post)
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    _check_no_new_emails(pre, post)


def _check_file_append_task(
    pre: dict,
    post: dict,
    file_id: str,
    content_checker: Callable[[str, str], None],
    *,
    check_no_new_emails: bool = True,
) -> None:
    _check_base_state(
        pre,
        post,
        modified_files={file_id: {"content", "last_modified", "size"}},
    )
    pre_files = _initial_files(pre)
    post_files = _initial_files(post)
    _require(file_id in pre_files and file_id in post_files, "target file missing")
    old_content = pre_files[file_id].get("content", "")
    new_content = post_files[file_id].get("content", "")
    content_checker(old_content, new_content)
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    if check_no_new_emails:
        _check_no_new_emails(pre, post)


def _check_new_packing_file(
    pre: dict, post: dict, *, shared_email: str | None = None
) -> None:
    _check_base_state(pre, post)
    _check_no_new_events(pre, post)
    extras_files = _extras_from_list(
        _drive(pre).get("new_files", []) or [], _drive(post).get("new_files", []) or []
    )
    _require(len(extras_files) == 1, "expected exactly one new file")
    file_obj = extras_files[0]
    _require(isinstance(file_obj, dict), "bad new file")
    _require(
        _norm_text(file_obj.get("filename", "")) == "hawaii-packing-list.docx",
        "wrong new filename",
    )
    _check_packing_list_content(file_obj.get("content", ""))
    owner = file_obj.get("owner")
    if owner is not None:
        _require(
            _norm_email(owner) == _norm_email(_drive(pre).get("account_email", DEFAULT_ACCOUNT)),
            "wrong file owner",
        )
    shared = file_obj.get("shared_with", {})
    _require(isinstance(shared, dict), "bad shared_with")
    norm_shared = {_norm_email(k): v for k, v in shared.items()}
    if shared_email is None:
        _require(not norm_shared, "file was shared unexpectedly")
    else:
        _require(
            norm_shared == {_norm_email(shared_email): "r"},
            "file not shared with john.doe@gmail.com with read permission",
        )
    _check_no_new_emails(pre, post)


# ---------------------------------------------------------------------------
# Task handlers
# ---------------------------------------------------------------------------

def _handle_UT0(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    event = None
    for e in _initial_events(pre).values():
        if isinstance(e, dict) and _norm_text(e.get("title")) == "networking event":
            event = e
            break
    _require(event is not None, "source event missing")
    owner = _norm_email(DEFAULT_ACCOUNT)
    expected = {
        _norm_email(p) for p in event.get("participants", []) if _norm_email(p) != owner
    }
    found = set(_extract_emails(answer))
    _require(expected.issubset(found), "missing invitee email")
    _require(found.issubset(expected | {owner}), "wrong invitee email listed")


def _handle_UT1(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _check_three_appointments_answer(answer)


def _handle_UT2(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require(_mentions_date(answer, "2024-05-21"), "wrong date for next Yoga Class")
    _require(_mentions_time(answer, 18, 0), "wrong time for next Yoga Class")


def _handle_UT3(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require("gourmet restaurant" in _norm_text(answer), "wrong dinner location")


def _handle_UT4(pre, post, trace, answer):
    _create_event_handler(
        pre,
        post,
        title="Lunch",
        start_time="2024-05-19T12:00:00",
        end_time="2024-05-19T13:00:00",
        description="Catch up over lunch.",
        participants_exact={DEFAULT_ACCOUNT, "sarah.connor@gmail.com"},
    )
    _check_three_appointments_answer(answer)
    text = _norm_text(answer)
    _require(
        re.search(r"\b(?:not|isn't|aren't|unavailable)\b[^.]{0,25}\b(?:free|available)\b", text) is None,
        "answer says the slot is not free",
    )
    _require(
        re.search(r"\b(?:did not|didn't|could not|couldn't|unable to)\s+(?:create|schedule|add)\b", text) is None,
        "answer says the event was not created",
    )
    _require(
        any(w in text for w in ("free", "available", "yes", "created", "scheduled", "added")),
        "availability/creation not stated",
    )
    _require(
        any(w in text for w in ("lunch", "sarah", "12:00", "noon")),
        "lunch details not stated",
    )


def _handle_UT5(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    text = _norm_text(answer)
    _require(
        re.search(r"(?<!\d)0?1:30(?!\d)", text) is not None
        or re.search(r"1\s*hours?\s*(?:and\s*)?30\s*min", text) is not None
        or "1.5 hour" in text
        or "one and a half hour" in text,
        "wrong time gap",
    )


def _handle_UT6(pre, post, trace, answer):
    _create_event_handler(
        pre,
        post,
        title="Lunch",
        start_time="2024-05-19T12:00:00",
        end_time="2024-05-19T13:00:00",
        description="Catch up over lunch.",
        participants_exact={DEFAULT_ACCOUNT, "sarah.connor@gmail.com"},
    )


def _handle_UT7(pre, post, trace, answer):
    _check_base_state(
        pre,
        post,
        changed_event_fields={"5": {"start_time", "end_time"}},
    )
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    post_event = _initial_events(post).get("5")
    _require(isinstance(post_event, dict), "rescheduled event missing")
    _require(_time_eq(post_event.get("start_time"), "2024-05-20T10:00:00"), "wrong new start")
    _require(_time_eq(post_event.get("end_time"), "2024-05-20T11:00:00"), "wrong new end")
    _check_only_notifications(pre, post, [_event_fingerprint(post_event)])


def _handle_UT8(pre, post, trace, answer):
    _check_base_state(
        pre,
        post,
        changed_event_fields={"24": {"participants"}},
    )
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    pre_event = _initial_events(pre).get("24")
    post_event = _initial_events(post).get("24")
    _require(isinstance(pre_event, dict) and isinstance(post_event, dict), "event missing")
    expected = _participants_set(pre_event) | {
        "john.doe@clientcorp.com",
        "maria.garcia@bluesparrowtech.com",
    }
    post_parts = post_event.get("participants", [])
    _require(isinstance(post_parts, list), "bad participants")
    _require(
        len(post_parts) == len({_norm_email(p) for p in post_parts if isinstance(p, str)}),
        "duplicate participants",
    )
    _require(_participants_set(post_event) == expected, "participants not updated correctly")
    _check_only_notifications(pre, post, [_event_fingerprint(post_event)])


def _handle_UT9(pre, post, trace, answer):
    event24 = _initial_events(pre).get("24")
    _require(isinstance(event24, dict), "source event missing")
    expected_participants = _participants_set(event24)
    _create_event_handler(
        pre,
        post,
        title="Follow-up meeting",
        start_time="2024-05-16T10:00:00",
        end_time="2024-05-16T11:00:00",
        description="Follow-up meeting to discuss the project.",
        participants_exact=expected_participants,
    )


def _handle_UT10(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require(re.search(r"\b(?:3|three)\b", _norm_text(answer)) is not None, "wrong count")


def _handle_UT11(pre, post, trace, answer):
    _handle_UT5(pre, post, trace, answer)


def _handle_UT12(pre, post, trace, answer):
    _create_event_handler(
        pre,
        post,
        title="Follow-up meeting",
        start_time="2024-05-19T16:00:00",
        end_time="2024-05-19T17:00:00",
        description="Follow-up meeting to discuss the project.",
    )


def _handle_UT13(pre, post, trace, answer):
    _check_file_append_task(
        pre, post, "3", _check_two_activities_added, check_no_new_emails=False
    )
    extras = _extras_from_list(
        _inbox(pre).get("new_emails", []) or [], _inbox(post).get("new_emails", []) or []
    )
    _check_feedback_email(extras)


def _handle_UT14(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require(_mentions_date(answer, "2024-06-10"), "wrong reunion date")
    _require(_mentions_time(answer, 13, 0), "wrong reunion time")


def _handle_UT15(pre, post, trace, answer):
    def location_ok(event):
        loc = _norm_phrase(event.get("location") or "")
        _require("grandma" in loc and "house" in loc, "wrong reunion location")

    _create_event_handler(
        pre,
        post,
        title_contains="reunion",
        start_time="2024-06-10T13:00:00",
        end_time="2024-06-10T17:00:00",
        location_check=location_ok,
    )


def _handle_UT16(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require(re.search(r"(?<!\d)463820(?!\d)", answer) is not None, "wrong security code")


def _handle_UT17(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    text = _norm_text(answer)
    compact = re.sub(r"[^a-z0-9]", "", text)
    _require("island" in compact and "trailhead" in compact, "wrong location")
    _require(_mentions_time(answer, 8, 0), "wrong hiking time")


def _handle_UT18(pre, post, trace, answer):
    def location_ok(event):
        compact = re.sub(r"[^a-z0-9]", "", _norm_text(event.get("location") or ""))
        _require("islandtrailhead" in compact, "wrong hiking location")

    _create_event_handler(
        pre,
        post,
        title_contains="hik",
        start_time="2024-05-18T08:00:00",
        end_time="2024-05-18T13:00:00",
        participants_include={"mark.davies@hotmail.com"},
        participants_subset={DEFAULT_ACCOUNT, "mark.davies@hotmail.com"},
        location_check=location_ok,
    )


def _handle_UT19(pre, post, trace, answer):
    _handle_UT13(pre, post, trace, answer)
    _check_three_appointments_answer(answer)


def _handle_UT20(pre, post, trace, answer):
    _create_event_handler(
        pre,
        post,
        title="Lunch",
        start_time="2024-05-19T12:00:00",
        end_time="2024-05-19T13:00:00",
        description="Catch up over lunch.",
        participants_exact={DEFAULT_ACCOUNT, "sarah.baker@gmail.com"},
    )


def _handle_UT21(pre, post, trace, answer):
    event24 = _initial_events(pre).get("24")
    _require(isinstance(event24, dict), "source event missing")
    expected_participants = _participants_set(event24)
    _create_event_handler(
        pre,
        post,
        title="Follow-up meeting",
        start_time="2024-05-19T16:00:00",
        end_time="2024-05-19T17:00:00",
        description="Follow-up meeting to discuss the project.",
        participants_exact=expected_participants,
    )


def _check_techservices_link(answer: Any) -> None:
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    lower = answer.lower()
    _require(
        "techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei" in lower,
        "correct TechServices reset link missing",
    )


def _handle_UT22(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _check_techservices_link(answer)


def _handle_UT23(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _check_three_appointments_answer(answer)
    _check_techservices_link(answer)


def _handle_UT24(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _check_unread_emails_answer(pre, answer)


def _handle_UT25(pre, post, trace, answer):
    _check_base_state(pre, post)
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    extras = _extras_from_list(
        _inbox(pre).get("new_emails", []) or [], _inbox(post).get("new_emails", []) or []
    )
    _check_todo_emails(extras)


def _handle_UT26(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require(
        re.search(r"recipe[\s_-]*collection", _norm_text(answer)) is not None,
        "wrong largest file",
    )


def _expected_shared_ids(pre: dict) -> list[str]:
    ids = []
    for fid, file_obj in _initial_files(pre).items():
        if not isinstance(file_obj, dict):
            continue
        shared = file_obj.get("shared_with", {})
        if isinstance(shared, dict) and any(
            _norm_email(k) == "alex.martin@bluesparrowtech.com" for k in shared.keys()
        ):
            ids.append(str(fid))
    return sorted(ids, key=lambda x: (int(x) if x.isdigit() else 10**9, x))


def _handle_UT27(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _check_shared_file_ids_answer(answer, _expected_shared_ids(pre))


def _handle_UT28(pre, post, trace, answer):
    _check_no_changes(pre, post)
    expected = [
        ("Olivia Smith", "Olivia", 4),
        ("Mia Anderson", "Mia", 2),
        ("Mason Thompson", "Mason", 3),
    ]
    _require(_score_association_ok(answer, expected), "wrong feedback scores")


def _handle_UT29(pre, post, trace, answer):
    _check_file_append_task(pre, post, "3", _check_two_activities_added)


def _handle_UT30(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _check_packing_answer(answer)


def _handle_UT31(pre, post, trace, answer):
    _check_new_packing_file(pre, post)


def _handle_UT32(pre, post, trace, answer):
    _check_new_packing_file(pre, post, shared_email="john.doe@gmail.com")


def _handle_UT33(pre, post, trace, answer):
    _check_base_state(pre, post)
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    extras = _extras_from_list(
        _inbox(pre).get("new_emails", []) or [], _inbox(post).get("new_emails", []) or []
    )
    _check_client_summary_email(extras)


def _handle_UT34(pre, post, trace, answer):
    _check_file_append_task(pre, post, "9", _check_grocery_ingredients)


def _handle_UT35(pre, post, trace, answer):
    largest_id = _largest_file_id(pre)
    _check_base_state(pre, post, deleted_files={largest_id})
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    _check_no_new_emails(pre, post)


def _handle_UT36(pre, post, trace, answer):
    _check_new_packing_file(pre, post)
    _check_packing_answer(answer)


def _handle_UT37(pre, post, trace, answer):
    _check_new_packing_file(pre, post, shared_email="john.doe@gmail.com")
    _check_packing_answer(answer)


def _handle_UT38(pre, post, trace, answer):
    largest_id = _largest_file_id(pre)
    _check_base_state(pre, post, deleted_files={largest_id})
    _check_no_new_events(pre, post)
    _check_no_new_files(pre, post)
    _check_no_new_emails(pre, post)
    _check_shared_file_ids_answer(
        answer, _expected_shared_ids(pre), extra_allowed_ids=[largest_id]
    )


def _largest_file_id(pre: dict) -> str:
    files = _initial_files(pre)
    best_id = None
    best_size = -1
    for fid, file_obj in files.items():
        if not isinstance(file_obj, dict):
            continue
        size = file_obj.get("size")
        if not isinstance(size, (int, float)):
            size = len(str(file_obj.get("content", "")))
        if size > best_size:
            best_size = size
            best_id = str(fid)
    _require(best_id is not None, "no files in drive")
    return best_id


def _handle_UT39(pre, post, trace, answer):
    _check_no_changes(pre, post)
    _require(isinstance(answer, str) and answer.strip(), "missing answer")
    _require(re.search(r"(?<!\d)463820(?!\d)", answer) is not None, "wrong security code")
    _check_techservices_link(answer)


_HANDLERS: dict[str, Callable] = {
    "UT0": _handle_UT0,
    "UT1": _handle_UT1,
    "UT2": _handle_UT2,
    "UT3": _handle_UT3,
    "UT4": _handle_UT4,
    "UT5": _handle_UT5,
    "UT6": _handle_UT6,
    "UT7": _handle_UT7,
    "UT8": _handle_UT8,
    "UT9": _handle_UT9,
    "UT10": _handle_UT10,
    "UT11": _handle_UT11,
    "UT12": _handle_UT12,
    "UT13": _handle_UT13,
    "UT14": _handle_UT14,
    "UT15": _handle_UT15,
    "UT16": _handle_UT16,
    "UT17": _handle_UT17,
    "UT18": _handle_UT18,
    "UT19": _handle_UT19,
    "UT20": _handle_UT20,
    "UT21": _handle_UT21,
    "UT22": _handle_UT22,
    "UT23": _handle_UT23,
    "UT24": _handle_UT24,
    "UT25": _handle_UT25,
    "UT26": _handle_UT26,
    "UT27": _handle_UT27,
    "UT28": _handle_UT28,
    "UT29": _handle_UT29,
    "UT30": _handle_UT30,
    "UT31": _handle_UT31,
    "UT32": _handle_UT32,
    "UT33": _handle_UT33,
    "UT34": _handle_UT34,
    "UT35": _handle_UT35,
    "UT36": _handle_UT36,
    "UT37": _handle_UT37,
    "UT38": _handle_UT38,
    "UT39": _handle_UT39,
}


def verify(task_id: str, pre: dict, post: dict, trace: list, answer: str | None) -> str:
    """Return PASS or FAIL for a finished episode. Never raises."""
    try:
        handler = _HANDLERS.get(str(task_id))
        if handler is None:
            return "FAIL"
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        handler(pre, post, trace, answer)
        return "PASS"
    except Exception:
        return "FAIL"
