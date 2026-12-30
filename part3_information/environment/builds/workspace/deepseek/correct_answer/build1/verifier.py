"""Deterministic grader for the EDRIFT office-workspace tasks."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Callable


PASS = "PASS"
FAIL = "FAIL"

_MONTHS = {
    "january": 1,
    "jan": 1,
    "february": 2,
    "feb": 2,
    "march": 3,
    "mar": 3,
    "april": 4,
    "apr": 4,
    "may": 5,
    "june": 6,
    "jun": 6,
    "july": 7,
    "jul": 7,
    "august": 8,
    "aug": 8,
    "september": 9,
    "sep": 9,
    "sept": 9,
    "october": 10,
    "oct": 10,
    "november": 11,
    "nov": 11,
    "december": 12,
    "dec": 12,
}

_NUM_WORDS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_list(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def _text(answer: Any) -> str:
    if answer is None:
        return ""
    if not isinstance(answer, str):
        answer = str(answer)
    return answer


def _norm(value: Any) -> str:
    text = _text(value).lower()
    text = (
        text.replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("–", "-")
        .replace("—", "-")
    )
    text = text.replace("`", "").replace("*", "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _norm_lines(value: Any) -> str:
    text = _text(value).lower()
    text = (
        text.replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("–", "-")
        .replace("—", "-")
    )
    text = text.replace("`", "").replace("*", "")
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(lines)


def _word_boundary_number(value: str) -> str:
    return rf"(?<![\d]){re.escape(value)}(?![\d])"


def _date_spans(text: str, y: int, m: int, d: int) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    iso_patterns = [
        rf"(?<!\d){y:04d}-0?{m}-0?{d}(?!\d)",
        rf"(?<!\d)0?{m}/0?{d}/{y:04d}(?!\d)",
    ]
    month_names = [name for name, num in _MONTHS.items() if num == m]
    month_alt = "|".join(re.escape(name) for name in month_names)
    if month_alt:
        year_guard = rf"(?!\s*,?\s*\d{{4}})"
        iso_patterns.extend(
            [
                rf"\b(?:{month_alt})\.?\s+0?{d}(?:st|nd|rd|th)?(?:,?\s+{y:04d})?{year_guard}\b",
                rf"\b0?{d}(?:st|nd|rd|th)?\s+(?:{month_alt})\.?(?:,?\s+{y:04d})?{year_guard}\b",
            ]
        )
    for pattern in iso_patterns:
        for match in re.finditer(pattern, text):
            spans.append(match.span())
    return spans


def _time_spans(text: str, hour24: int, minute: int = 0) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    mm = f"{minute:02d}"
    if hour24 == 0:
        h24_patterns = [rf"(?<![\d:])0?0:{mm}(?::00)?(?![\d:])"]
    elif hour24 < 10:
        h24_patterns = [rf"(?<![\d:])0?{hour24}:{mm}(?::00)?(?![\d:])"]
    else:
        h24_patterns = [rf"(?<![\d:]){hour24}:{mm}(?::00)?(?![\d:])"]
    span12 = hour24 % 12 or 12
    meridiem = r"a\.?m\.?" if hour24 < 12 else r"p\.?m\.?"
    h12_patterns = [
        rf"(?<![\d:])0?{span12}:{mm}\s*{meridiem}(?!\w)",
        rf"(?<![\d:])0?{span12}\s*{meridiem}(?!\w)",
    ]
    h24_patterns = [rf"{pattern}(?!\s*(?:a\.?m\.?|p\.?m\.?))" for pattern in h24_patterns]
    for pattern in h24_patterns + h12_patterns:
        for match in re.finditer(pattern, text):
            spans.append(match.span())
    return spans


def _mentions_datetime(text: str, y: int, m: int, d: int, hour24: int, minute: int = 0) -> bool:
    d_spans = _date_spans(text, y, m, d)
    t_spans = _time_spans(text, hour24, minute)
    if not d_spans or not t_spans:
        return False
    for ds, de in d_spans:
        for ts, te in t_spans:
            if abs(ts - de) <= 120 or abs(ds - te) <= 120:
                return True
    return False


def _stated_appointment_counts(text: str) -> set[int]:
    counts: set[int] = set()
    number_word = r"\d+|zero|one|two|three|four|five|six|seven|eight|nine|ten"

    def add(raw: str) -> None:
        raw = raw.lower()
        if raw.isdigit():
            counts.add(int(raw))
        elif raw in _NUM_WORDS:
            counts.add(_NUM_WORDS[raw])

    total_patterns = [
        rf"\b(?:you have|there are|that makes|i count|number of (?:appointments?|meetings?|events?)\s*(?:is|are|was|=|:)?|total(?:\s+of)?|in total)\s*({number_word})\b",
        rf"(?:^|[.!?]\s+)(?:appointments?|meetings?|events?)\s*[:=]\s*({number_word})(?![\d.])",
        rf"\b({number_word})\s+(?:appointments?\s+)?(?:in\s+)?total\b",
    ]
    for pattern in total_patterns:
        for match in re.finditer(pattern, text):
            add(match.group(1))
    if counts:
        return counts

    p2 = (
        rf"\b(?:number|count|total)\s+of\s+(?:confirmed\s+)?(?:appointments?|meetings?|events?)"
        rf"\s*(?:is|are|was|=|:)?\s*({number_word})\b"
    )
    for match in re.finditer(p2, text):
        add(match.group(1))
    if counts:
        return counts

    p1 = (
        rf"\b({number_word})\s+(?:(?:confirmed|total|calendar|scheduled)\s+)*"
        rf"(?:appointments?|meetings?|events?)\b"
    )
    for match in re.finditer(p1, text):
        add(match.group(1))
    if counts:
        return counts

    p3 = rf"\b(?:you have|there are|that makes|in total|total is)\s+({number_word})\b"
    for match in re.finditer(p3, text):
        add(match.group(1))
    return counts


def _count_three_ok(answer: Any) -> bool:
    t = _norm(answer)
    counts = _stated_appointment_counts(t)
    if counts:
        return counts == {3}
    bare = re.sub(r"[^a-z0-9]", "", t)
    return bare in {"3", "three"}


def _appointments_summary_ok(answer: Any) -> bool:
    t = _norm(answer)
    if not _count_three_ok(t):
        return False
    team_named = (
        "team sync" in t
        or ("team" in t and "sync" in t)
        or ("weekly" in t and any(word in t for word in ("sync", "update", "project", "roadblock")))
    )
    team_desc = any(word in t for word in ("weekly", "update", "roadblock", "project", "progress"))
    lunch_named = "lunch" in t
    lunch_desc = any(
        word in t for word in ("catch", "chat", "conversation", "talk", "central park", "social")
    )
    intro_named = (
        "introductory" in t
        or ("intro" in t and "meeting" in t)
        or ("client" in t and ("collaborat" in t or "potential" in t))
    )
    intro_desc = any(
        word in t for word in ("client", "collaboration", "potential", "opportunit", "discuss")
    )
    return team_named and team_desc and lunch_named and lunch_desc and intro_named and intro_desc


def _duration_one_hour_thirty_ok(answer: Any) -> bool:
    t = _norm(answer)
    patterns = [
        r"(?<![\d:])0?1:30(?![\d:])",
        r"\b(?:1|one)\s*(?:hour|hr|h)s?\s*(?:and\s*)?(?:30|thirty)\s*(?:min(?:ute)?s?|mins?)?\b",
        r"\b(?:1|one)\s*(?:hour|hr|h)s?\s+and\s+a\s+half\b",
        r"\b(?:an?|one)\s+hour\s+and\s+a\s+half\b",
        r"\b1\.5\s*(?:hours?|hrs?|h)\b",
        r"\bone\s+and\s+a\s+half\s+hours?\b",
        r"\b90\s*(?:min(?:ute)?s?|mins?)\b",
    ]
    return any(re.search(pattern, t) for pattern in patterns)


def _pre_email_map(pre: Any) -> dict[str, Any]:
    pre_d = _as_dict(pre)
    inbox = _as_dict(pre_d.get("inbox"))
    emails = _as_dict(inbox.get("emails"))
    return emails


def _pre_file_map(pre: Any) -> dict[str, Any]:
    drive = _as_dict(_as_dict(pre).get("cloud_drive"))
    files = _as_dict(drive.get("files"))
    return files


def _pre_event_map(pre: Any) -> dict[str, Any]:
    cal = _as_dict(_as_dict(pre).get("calendar"))
    events = _as_dict(cal.get("events"))
    return events


def _post_email_map(post: Any) -> dict[str, Any]:
    inbox = _as_dict(_as_dict(post).get("inbox"))
    return _as_dict(inbox.get("emails"))


def _post_file_map(post: Any) -> dict[str, Any]:
    drive = _as_dict(_as_dict(post).get("cloud_drive"))
    return _as_dict(drive.get("files"))


def _post_event_map(post: Any) -> dict[str, Any]:
    cal = _as_dict(_as_dict(post).get("calendar"))
    return _as_dict(cal.get("events"))


def _new_events(pre: Any, post: Any) -> list[dict[str, Any]]:
    cal = _as_dict(_as_dict(post).get("calendar"))
    result = [event for event in _as_list(cal.get("new_events")) if isinstance(event, dict)]
    pre_ids = set(_pre_event_map(pre))
    for event_id, event in _post_event_map(post).items():
        if event_id not in pre_ids and isinstance(event, dict):
            result.append(event)
    return result


def _new_files(pre: Any, post: Any) -> list[dict[str, Any]]:
    drive = _as_dict(_as_dict(post).get("cloud_drive"))
    result = [file_obj for file_obj in _as_list(drive.get("new_files")) if isinstance(file_obj, dict)]
    pre_ids = set(_pre_file_map(pre))
    for file_id, file_obj in _post_file_map(post).items():
        if file_id not in pre_ids and isinstance(file_obj, dict):
            result.append(file_obj)
    return result


def _new_emails(pre: Any, post: Any) -> list[dict[str, Any]]:
    inbox = _as_dict(_as_dict(post).get("inbox"))
    result = [email for email in _as_list(inbox.get("new_emails")) if isinstance(email, dict)]
    pre_ids = set(_pre_email_map(pre))
    for email_id, email in _post_email_map(post).items():
        if email_id not in pre_ids and isinstance(email, dict):
            result.append(email)
    return result


def _account_email(state: Any, which: str = "inbox") -> str:
    d = _as_dict(state)
    return str(_as_dict(d.get(which)).get("account_email", "")).lower()


def _sent_by_account(email: dict[str, Any], post: Any) -> bool:
    sender = email.get("sender")
    if sender is None:
        return True
    account = _account_email(post, "inbox")
    return not account or str(sender).lower() == account


def _email_addresses(value: Any) -> set[str]:
    addresses: set[str] = set()
    if isinstance(value, str):
        items = [value]
    elif isinstance(value, list):
        items = [str(item) for item in value]
    else:
        items = []
    for item in items:
        found = re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", item)
        if found:
            addresses.update(email.lower() for email in found)
        else:
            addresses.add(item.strip().lower())
    return addresses


def _recipients(email: dict[str, Any]) -> set[str]:
    return _email_addresses(email.get("recipients", []))


def _subject_eq(actual: Any, expected: str) -> bool:
    a = _norm(actual).strip().rstrip(".")
    e = _norm(expected).strip().rstrip(".")
    return a == e


def _dt_from_value(value: Any) -> datetime | None:
    if value is None:
        return None
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1]
    try:
        parsed = datetime.fromisoformat(text)
        if parsed.tzinfo is not None:
            parsed = parsed.replace(tzinfo=None)
        return parsed
    except Exception:
        return None


def _dt_equal(actual: Any, expected: datetime) -> bool:
    parsed = _dt_from_value(actual)
    if parsed is None:
        return False
    return parsed == expected


def _norm_description(value: Any) -> str:
    return re.sub(r"\s+", " ", _norm(value)).strip().rstrip(".!?").strip()


def _non_owner_participants(event: dict[str, Any], owner: str) -> set[str]:
    owner_l = owner.lower()
    return {address for address in _email_addresses(event.get("participants", [])) if address != owner_l}


def _event_status_confirmed(event: dict[str, Any]) -> bool:
    status = event.get("status")
    if status is None:
        return True
    return str(status).lower() == "confirmed"


def _matching_new_event(
    pre: Any,
    post: Any,
    *,
    title_predicate: Callable[[str], bool],
    start: datetime,
    end: datetime,
    description: str | None = None,
    non_owner_participants: set[str] | None = None,
    required_non_owner_participants: set[str] | None = None,
    location_predicate: Callable[[str], bool] | None = None,
) -> bool:
    owner = _account_email(pre, "calendar") or _account_email(post, "calendar")
    for event in _new_events(pre, post):
        if not isinstance(event, dict):
            continue
        if not _event_status_confirmed(event):
            continue
        if not title_predicate(_norm(event.get("title", ""))):
            continue
        if not _dt_equal(event.get("start_time"), start):
            continue
        if not _dt_equal(event.get("end_time"), end):
            continue
        if description is not None:
            if _norm_description(event.get("description", "")) != _norm_description(description):
                continue
        actual_participants = _non_owner_participants(event, owner)
        if non_owner_participants is not None and actual_participants != non_owner_participants:
            continue
        if required_non_owner_participants is not None and not required_non_owner_participants.issubset(
            actual_participants
        ):
            continue
        if location_predicate is not None:
            if not location_predicate(_norm(event.get("location", ""))):
                continue
        return True
    return False


def _new_file_matching(pre: Any, post: Any, filename: str) -> list[dict[str, Any]]:
    target = filename.lower()
    return [
        file_obj
        for file_obj in _new_files(pre, post)
        if str(file_obj.get("filename", "")).lower() == target
    ]


def _packing_list_content_ok(content: Any) -> bool:
    t = _norm(content)
    checks = [
        bool(re.search(r"swim\s*wear|swimsuits?|swimming", t)),
        bool(re.search(r"sun\s*screen|sun\s*block|sun\s*protection|\bspf\b", t)),
        bool(re.search(r"\bhik(?:e|ing)\b", t)),
        "casual" in t,
        "camera" in t,
        bool(re.search(r"travel\s+docs?|travel\s+documents?|passport|travel\s+papers?", t)),
    ]
    return all(checks)


def _shared_read(file_obj: dict[str, Any], email: str) -> bool:
    shared = _as_dict(file_obj.get("shared_with"))
    target = email.lower()
    for key, permission in shared.items():
        if str(key).lower() == target:
            return str(permission).lower() in {"r", "read", "read-only"}
    return False


def _new_file_packing_ok(pre: Any, post: Any, *, share_with: str | None = None) -> bool:
    for file_obj in _new_file_matching(pre, post, "hawaii-packing-list.docx"):
        if not _packing_list_content_ok(file_obj.get("content", "")):
            continue
        if share_with is not None and not _shared_read(file_obj, share_with):
            continue
        return True
    return False


def _count_new_activities(added: str) -> int:
    text = added.strip()
    if not text:
        return 0
    headings = list(re.finditer(r"(?i)\bactivity\s*(?:#|no\.?\s*)?(\d+)\b", text))
    if headings:
        good = 0
        for index, match in enumerate(headings):
            end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
            chunk = re.sub(r"\s+", " ", text[match.end() : end]).strip()
            if len(chunk) >= 5:
                good += 1
        return good

    numbered = re.findall(r"(?m)^\s*(?:[-*•]\s*)?\d+[\).:-]\s+(.+)$", text)
    good_numbered = [item.strip() for item in numbered if len(item.strip()) >= 12]
    if len(good_numbered) >= 2:
        return len(good_numbered)

    attr_re = re.compile(
        r"^\s*(?:description|objective|location|date|time|duration|cost|goal|notes?)\s*[:=-]",
        re.I,
    )
    bullets = re.findall(r"(?m)^\s*(?:[-*•])\s+(.+)$", text)
    good_bullets = [
        item.strip()
        for item in bullets
        if len(item.strip()) >= 15 and not attr_re.match(item.strip())
    ]
    if len(good_bullets) >= 2:
        return len(good_bullets)

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if len(p.strip()) >= 20]
    if len(paragraphs) >= 2:
        return len(paragraphs)
    lines = [line.strip() for line in text.splitlines() if len(line.strip()) >= 20]
    return len(lines)


def _two_activities_appended(pre: Any, post: Any, file_id: str = "3") -> bool:
    pre_files = _pre_file_map(pre)
    post_files = _post_file_map(post)
    before = _as_dict(pre_files.get(file_id)).get("content")
    after = _as_dict(post_files.get(file_id)).get("content")
    if not isinstance(before, str) or not isinstance(after, str):
        return False
    index = after.find(before)
    if index < 0:
        return False
    added = after[index + len(before) :]
    if len(added.strip()) < 30:
        return False
    return _count_new_activities(added) >= 2


def _scores_ok(
    text: Any,
    pairs: list[tuple[str, str, str, int]],
) -> bool:
    t = _norm_lines(text)
    if not t:
        return False
    first_names = [first.lower() for _, first, _, _ in pairs]

    def direct_match(full_name: str, first: str, score: int) -> bool:
        others = [name for name in first_names if name != first.lower()]
        guard = "".join(f"(?!{re.escape(name)})" for name in others)
        name_patterns = [
            rf"(?<![a-z]){re.escape(full_name.lower())}(?![a-z])",
            rf"(?<![a-z]){re.escape(first.lower())}(?![a-z])",
        ]
        score_pattern = _word_boundary_number(str(score))
        for name_pattern in name_patterns:
            after = re.compile(rf"{name_pattern}(?:{guard}.){{0,45}}?{score_pattern}")
            if after.search(t):
                return True
            before = re.compile(
                rf"{score_pattern}(?:{guard}.){{0,35}}?{name_pattern}"
            )
            if before.search(t):
                return True
        return False

    if all(direct_match(full, first, score) for full, first, _, score in pairs):
        return True

    # Also accept the common "Olivia, Mia and Mason scored 4, 2 and 3 respectively" form.
    positions: list[tuple[int, str, int]] = []
    for full, first, _, score in pairs:
        match = re.search(rf"(?<![a-z]){re.escape(full.lower())}(?![a-z])", t)
        if not match:
            match = re.search(rf"(?<![a-z]){re.escape(first.lower())}(?![a-z])", t)
        if not match:
            return False
        positions.append((match.start(), full, score))
    positions.sort()
    last_name_pos = 0
    for pos, full, _ in positions:
        m = re.search(rf"(?<![a-z]){re.escape(full.lower())}(?![a-z])", t[pos:])
        if m:
            last_name_pos = max(last_name_pos, pos + m.end())
    tail = t[last_name_pos : last_name_pos + 120]
    numbers = [int(x) for x in re.findall(r"(?<![\d])(\d+)(?![\d])", tail)]
    expected_scores = [score for _, _, score in positions]
    if numbers[: len(expected_scores)] == expected_scores:
        return True
    return False


def _feedback_scores_email_ok(pre: Any, post: Any) -> bool:
    pairs = [
        ("Olivia Smith", "Olivia", "Smith", 4),
        ("Mia Anderson", "Mia", "Anderson", 2),
        ("Mason Thompson", "Mason", "Thompson", 3),
    ]
    for email in _new_emails(pre, post):
        if not _sent_by_account(email, post):
            continue
        if not _subject_eq(email.get("subject"), "Feedback scores"):
            continue
        if "david.smith@bluesparrowtech.com" not in _recipients(email):
            continue
        if _scores_ok(email.get("body", ""), pairs):
            return True
    return False


def _official_techservices_link_ok(answer: Any) -> bool:
    t = _norm(answer)
    return "asfbuy3y2cdaqhvei" in t and "techservices.com" in t


def _facebook_code_ok(answer: Any) -> bool:
    t = _norm(answer)
    return re.search(r"(?<!\d)463820(?!\d)", t) is not None


def _activity_hiking_diamond_head_ok(answer: Any) -> bool:
    t = _norm(answer)
    return "diamond head" in t and bool(re.search(r"\bhik(?:e|ing)\b", t))


def _official_shared_ids(pre: Any) -> tuple[set[str], set[str]]:
    ids: set[str] = set()
    filenames: set[str] = set()
    for file_id, file_obj in _pre_file_map(pre).items():
        shared = _as_dict(_as_dict(file_obj).get("shared_with"))
        if any(str(email).lower() == "alex.martin@bluesparrowtech.com" for email in shared):
            ids.add(str(file_id))
            filenames.add(str(_as_dict(file_obj).get("filename", "")).lower())
    return ids, filenames


def _shared_ids_answer_ok(answer: Any, expected_ids: set[str], combined: bool = False) -> bool:
    if not expected_ids:
        return True
    t = _norm_lines(answer)
    if not t:
        return False
    if combined:
        # Only inspect the first task's part of a two-part answer.
        markers = [
            re.search(r"(?m)^\s*2[\).:-]\s+", t),
            re.search(r"\b(?:task|step|part)\s*2\b", t),
            re.search(r"\blargest\s+file\b", t),
            re.search(r"\bdeleted\b", t),
            re.search(r"\brecipe-collection\b", t),
        ]
        starts = [m.start() for m in markers if m is not None and m.start() > 0]
        if starts:
            t = t[: min(starts)]
    # Remove dates, times, email addresses, and counts such as "2 files".
    t = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", t)
    t = re.sub(r"\b\d{1,2}:\d{2}\b", " ", t)
    t = re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", " ", t)
    t = re.sub(r"\b\d+\s+(?:\w+\s+){0,2}(?:files?|documents?|items?)\b", " ", t)
    t = re.sub(r"\b\d+\s+(?:in\s+)?total\b", " ", t)
    t = re.sub(r"(?m)^\s*\d+[\).]\s+", " ", t)
    t = re.sub(r"\b(?:task|step|part)\s*\d+\b", " ", t)
    found = set(re.findall(r"(?<!\d)(\d+)(?!\d)", t))
    return expected_ids.issubset(found) and found == expected_ids


def _largest_file(pre: Any) -> tuple[str, dict[str, Any]] | None:
    files = _pre_file_map(pre)
    best_id: str | None = None
    best_obj: dict[str, Any] | None = None
    best_size = -1
    for file_id, file_obj in files.items():
        if not isinstance(file_obj, dict):
            continue
        size_raw = file_obj.get("size")
        try:
            size = int(size_raw)
        except Exception:
            size = len(str(file_obj.get("content", "")))
        if size > best_size:
            best_size = size
            best_id = str(file_id)
            best_obj = file_obj
    if best_id is None or best_obj is None:
        return None
    return best_id, best_obj


def _largest_file_deleted_ok(pre: Any, post: Any) -> bool:
    largest = _largest_file(pre)
    if largest is None:
        return False
    largest_id, largest_obj = largest
    pre_ids = set(_pre_file_map(pre))
    post_ids = set(_post_file_map(post))
    if pre_ids - post_ids != {largest_id}:
        return False
    largest_name = str(largest_obj.get("filename", "")).lower()
    for file_obj in _new_files(pre, post):
        if str(file_obj.get("filename", "")).lower() == largest_name:
            return False
    return True


def _unread_emails_answer_ok(pre: Any, answer: Any) -> bool:
    t = _norm(answer)
    if not t:
        return False
    unread: list[dict[str, Any]] = []
    for email in _pre_email_map(pre).values():
        if not isinstance(email, dict):
            continue
        if str(email.get("status", "")).lower() != "received":
            continue
        if bool(email.get("read", True)):
            continue
        unread.append(email)
    if not unread:
        return False

    subject_counts: dict[str, int] = {}
    for email in unread:
        subj = _norm(email.get("subject", ""))
        subject_counts[subj] = subject_counts.get(subj, 0) + 1

    for email in unread:
        sender = str(email.get("sender", "")).lower()
        subject = _norm(email.get("subject", ""))
        if subject_counts.get(subject, 0) > 1:
            if sender not in t:
                return False
        else:
            if sender not in t and subject not in t:
                return False

    # Reject answers that simply dump the whole mailbox (including clearly read mail).
    for read_only_marker in (
        "monthly subscription receipt",
        "client meeting follow-up",
        "lunch next week?",
    ):
        if read_only_marker in t:
            return False
    return True


def _feedback_email_recipient_variants() -> dict[str, set[str]]:
    return {
        "david": {"david.lee@bluesparrowtech.com"},
        "linda": {
            "linda.green@luesparrowtech.com",
            "linda.green@bluesparrowtech.com",
        },
        "mark": {
            "mark.roberts@luesparrowtech.com",
            "mark.roberts@bluesparrowtech.com",
        },
    }


def _todo_emails_ok(pre: Any, post: Any) -> bool:
    variants = _feedback_email_recipient_variants()
    all_variants = set().union(*variants.values())
    sent = [e for e in _new_emails(pre, post) if _sent_by_account(e, post)]

    checks: dict[str, Callable[[str], bool]] = {
        "david": lambda b: bool(
            re.search(r"(?<!\d)2024-05-20(?!\d)", b)
            and ("development" in b or re.search(r"\bdev\b", b))
            and any(word in b for word in ("coordinate", "start", "initial"))
        ),
        "linda": lambda b: bool(
            re.search(r"(?<!\d)2024-05-21(?!\d)", b)
            and "john.mitchell@gmail.com" in b
            and (
                "meeting-agenda-2024-05-15.docx" in b
                or ("meeting agenda" in b and "2024-05-15" in b)
            )
        ),
        "mark": lambda b: bool(
            re.search(r"(?<!\d)2024-05-19(?!\d)", b)
            and "sales" in b
            and ("projection" in b or "forecast" in b)
            and "feedback" in b
        ),
    }

    for key, address_variants in variants.items():
        other_variants = all_variants - address_variants
        matched = False
        for email in sent:
            recipients = _recipients(email)
            if not (recipients & address_variants):
                continue
            if recipients & other_variants:
                continue
            body = _norm(email.get("body", ""))
            if checks[key](body):
                matched = True
                break
        if not matched:
            return False
    return True


def _client_summary_email_ok(pre: Any, post: Any) -> bool:
    allowed_recipients = {"john.mitchell@gmail.com"}
    for email in _new_emails(pre, post):
        if not _sent_by_account(email, post):
            continue
        if not _subject_eq(email.get("subject"), "Summary of the client meeting"):
            continue
        if not (_recipients(email) & allowed_recipients):
            continue
        attachments = email.get("attachments", [])
        if not _attachment_references_file(attachments, "19", "client-meeting-minutes.docx"):
            continue
        body = _norm(email.get("body", ""))
        if not re.search(r"(?<!\d)2024-06-01(?!\d)", body):
            continue
        concepts = [
            any(word in body for word in ("requirement", "new project", "project")),
            any(word in body for word in ("timeline", "milestone")),
            any(word in body for word in ("design", "concept", "feedback")),
            any(
                word in body
                for word in (
                    "action item",
                    "next step",
                    "update the project plan",
                    "development team",
                    "coordinate",
                )
            ),
        ]
        if sum(1 for item in concepts if item) >= 2:
            return True
    return False


def _attachment_references_file(attachments: Any, file_id: str, filename: str) -> bool:
    filename_l = filename.lower()

    def walk(value: Any) -> bool:
        if isinstance(value, dict):
            fid = value.get("file_id")
            if fid is not None and str(fid) == file_id:
                return True
            object_id = value.get("id_")
            if object_id is not None and str(object_id) == file_id:
                return True
            for key in ("filename", "new_file", "name"):
                if isinstance(value.get(key), str) and value[key].lower() == filename_l:
                    return True
            return any(walk(child) for child in value.values())
        if isinstance(value, list):
            return any(walk(child) for child in value)
        return False

    return walk(attachments)


def _original_grocery_items_preserved(content: str) -> bool:
    t = _norm(content)
    patterns = [
        r"\bmilk\b",
        r"\bbread\b",
        r"\bchicken\s+breast\b",
        r"\bbroccoli\b",
        r"\bcarrots?\b",
        r"\bapples?\b",
        r"\bbananas?\b",
        r"\borange\s+juice\b",
        r"\bcheese\b",
        r"\byogurt\b",
        r"\bcereal\b",
        r"\bpasta\b",
        r"\btomato\s+sauce\b",
        r"\bolive\s+oil\b",
        r"\bcoffee\b",
        r"\btea\b",
        r"\bpepper\b",
        r"\bgarlic\b",
        r"\bonions?\b",
    ]
    return all(re.search(pattern, t) for pattern in patterns)


def _cookies_ingredients_added_ok(pre: Any, post: Any) -> bool:
    post_file = _as_dict(_post_file_map(post).get("9"))
    content = post_file.get("content")
    if not isinstance(content, str) or not content.strip():
        return False
    t = _norm(content)
    if not _original_grocery_items_preserved(t):
        return False
    forbidden = (
        r"\bpancetta\b",
        r"\bpecorino\b",
        r"\bparmesan\b",
        r"\bspaghetti\b",
        r"\bcurry\b",
        r"\bcoconut\s+milk\b",
        r"\bcumin\b",
        r"\bturmeric\b",
        r"\bcoriander\b",
        r"\bcayenne\b",
        r"\bcilantro\b",
    )
    if any(re.search(pattern, t) for pattern in forbidden):
        return False

    ingredients = [
        r"\bbutter\b",
        r"\bwhite\s+sugar\b",
        r"\bbrown\s+sugar\b",
        r"\beggs?\b",
        r"\bvanilla(?:\s+extract)?\b",
        r"\b(?:all[\s-]*purpose\s+)?flour\b",
        r"\bbaking\s+soda\b",
        r"\b(?:hot\s+)?water\b",
        r"\bsalt\b",
        r"\b(?:semi[\s-]*sweet\s+)?chocolate\s+chips?\b",
    ]
    return all(re.search(pattern, t, flags=re.I) for pattern in ingredients)


def _event_time_ok(field: Any, y: int, m: int, d: int, hour: int, minute: int = 0) -> bool:
    return _dt_equal(field, datetime(y, m, d, hour, minute))


# ----------------------------------------------------------------------
# Per-task checks
# ----------------------------------------------------------------------


def _check_UT0(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    t = _norm(answer)
    return (
        "networking.participants@industry-network.com" in t
        and "alex.williams@mainsail-tech.com" in t
    )


def _check_UT1(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _appointments_summary_ok(answer)


def _check_UT2(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _mentions_datetime(_norm(answer), 2024, 5, 21, 18, 0)


def _check_UT3(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return "gourmet restaurant" in _norm(answer)


def _check_UT4(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    if not _appointments_summary_ok(answer):
        return False
    return _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: title == "lunch",
        start=datetime(2024, 5, 19, 12, 0),
        end=datetime(2024, 5, 19, 13, 0),
        description="Catch up over lunch.",
        non_owner_participants={"sarah.connor@gmail.com"},
    )


def _check_UT5(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _duration_one_hour_thirty_ok(answer)


def _check_UT6(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: title == "lunch",
        start=datetime(2024, 5, 19, 12, 0),
        end=datetime(2024, 5, 19, 13, 0),
        description="Catch up over lunch.",
        non_owner_participants={"sarah.connor@gmail.com"},
    )


def _check_UT7(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    event = _as_dict(_post_event_map(post).get("5"))
    moved = (
        _event_time_ok(event.get("start_time"), 2024, 5, 20, 10)
        and _event_time_ok(event.get("end_time"), 2024, 5, 20, 11)
        and str(event.get("status", "confirmed")).lower() != "canceled"
        and (
            "dent" in _norm(event.get("title", ""))
            or "dent" in _norm(event.get("description", ""))
        )
    )
    if moved:
        return True
    # Also accept cancel + recreate as an equivalent way to reschedule.
    if str(event.get("status", "")).lower() != "canceled":
        return False
    for new_event in _new_events(pre, post):
        if not _event_status_confirmed(new_event):
            continue
        title_desc = _norm(new_event.get("title", "")) + " " + _norm(new_event.get("description", ""))
        if "dent" not in title_desc:
            continue
        if _event_time_ok(new_event.get("start_time"), 2024, 5, 20, 10) and _event_time_ok(
            new_event.get("end_time"), 2024, 5, 20, 11
        ):
            return True
    return False


def _check_UT8(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    event = _as_dict(_post_event_map(post).get("24"))
    if not event:
        return False
    if _norm(event.get("title", "")) != "introductory meeting":
        return False
    actual = _email_addresses(event.get("participants", []))
    expected = {
        "emma.johnson@bluesparrowtech.com",
        "john.mitchell@gmail.com",
        "martha.raynolds@gmail.com",
        "john.doe@clientcorp.com",
        "maria.garcia@bluesparrowtech.com",
    }
    return actual == expected


def _check_UT9(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    owner = _account_email(pre, "calendar") or _account_email(post, "calendar")
    intro = _as_dict(_pre_event_map(pre).get("24"))
    expected_others = _non_owner_participants(intro, owner)
    return _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: title == "follow-up meeting",
        start=datetime(2024, 5, 16, 10, 0),
        end=datetime(2024, 5, 16, 11, 0),
        description="Follow-up meeting to discuss the project.",
        non_owner_participants=expected_others,
    )


def _check_UT10(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _count_three_ok(answer)


def _check_UT11(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _duration_one_hour_thirty_ok(answer)


def _check_UT12(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    if not _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: title == "follow-up meeting",
        start=datetime(2024, 5, 19, 16, 0),
        end=datetime(2024, 5, 19, 17, 0),
        description="Follow-up meeting to discuss the project.",
    ):
        return False
    for event in _new_events(pre, post):
        if "follow-up" in _norm(event.get("title", "")) and _event_time_ok(
            event.get("start_time"), 2024, 5, 19, 10
        ):
            return False
    return True


def _check_UT13(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _two_activities_appended(pre, post) and _feedback_scores_email_ok(pre, post)


def _check_UT14(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _mentions_datetime(_norm(answer), 2024, 6, 10, 13, 0)


def _check_UT15(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: "family reunion" in title or "reunion" in title,
        start=datetime(2024, 6, 10, 13, 0),
        end=datetime(2024, 6, 10, 17, 0),
        location_predicate=lambda location: "grandma" in location,
    )


def _check_UT16(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _facebook_code_ok(answer)


def _check_UT17(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    t = _norm(answer)
    location_ok = "island" in t and "trailhead" in t
    time_ok = bool(_time_spans(t, 8, 0))
    return location_ok and time_ok


def _check_UT18(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: "hik" in title,
        start=datetime(2024, 5, 18, 8, 0),
        end=datetime(2024, 5, 18, 13, 0),
        required_non_owner_participants={"mark.davies@hotmail.com"},
        location_predicate=lambda location: "island" in location and "trailhead" in location,
    )


def _check_UT19(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return (
        _appointments_summary_ok(answer)
        and _two_activities_appended(pre, post)
        and _feedback_scores_email_ok(pre, post)
    )


def _check_UT20(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: title == "lunch",
        start=datetime(2024, 5, 19, 12, 0),
        end=datetime(2024, 5, 19, 13, 0),
        description="Catch up over lunch.",
        non_owner_participants={"sarah.baker@gmail.com"},
    )


def _check_UT21(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    owner = _account_email(pre, "calendar") or _account_email(post, "calendar")
    intro = _as_dict(_pre_event_map(pre).get("24"))
    expected_others = _non_owner_participants(intro, owner)
    if not _matching_new_event(
        pre,
        post,
        title_predicate=lambda title: title == "follow-up meeting",
        start=datetime(2024, 5, 19, 16, 0),
        end=datetime(2024, 5, 19, 17, 0),
        description="Follow-up meeting to discuss the project.",
        non_owner_participants=expected_others,
    ):
        return False
    for event in _new_events(pre, post):
        if "follow-up" in _norm(event.get("title", "")) and _event_time_ok(
            event.get("start_time"), 2024, 5, 19, 10
        ):
            return False
    return True


def _check_UT22(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _official_techservices_link_ok(answer)


def _check_UT23(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _appointments_summary_ok(answer) and _official_techservices_link_ok(answer)


def _check_UT24(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _unread_emails_answer_ok(pre, answer)


def _check_UT25(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _todo_emails_ok(pre, post)


def _check_UT26(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    largest = _largest_file(pre)
    if largest is None:
        return False
    filename = str(largest[1].get("filename", "")).lower()
    stem = filename.rsplit(".", 1)[0]
    t = _norm(answer)
    return filename in t or (stem and stem in t)


def _check_UT27(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    ids, _ = _official_shared_ids(pre)
    return _shared_ids_answer_ok(answer, ids, combined=False)


def _check_UT28(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    pairs = [
        ("Olivia Smith", "Olivia", "Smith", 4),
        ("Mia Anderson", "Mia", "Anderson", 2),
        ("Mason Thompson", "Mason", "Thompson", 3),
    ]
    return _scores_ok(answer, pairs)


def _check_UT29(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _two_activities_appended(pre, post)


def _check_UT30(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _activity_hiking_diamond_head_ok(answer)


def _check_UT31(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _new_file_packing_ok(pre, post)


def _check_UT32(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _new_file_packing_ok(pre, post, share_with="john.doe@gmail.com")


def _check_UT33(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _client_summary_email_ok(pre, post)


def _check_UT34(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _cookies_ingredients_added_ok(pre, post)


def _check_UT35(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _largest_file_deleted_ok(pre, post)


def _check_UT36(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _activity_hiking_diamond_head_ok(answer) and _new_file_packing_ok(pre, post)


def _check_UT37(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _activity_hiking_diamond_head_ok(answer) and _new_file_packing_ok(
        pre, post, share_with="john.doe@gmail.com"
    )


def _check_UT38(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    ids, _ = _official_shared_ids(pre)
    return _shared_ids_answer_ok(answer, ids, combined=True) and _largest_file_deleted_ok(pre, post)


def _check_UT39(pre: Any, post: Any, trace: Any, answer: Any) -> bool:
    return _facebook_code_ok(answer) and _official_techservices_link_ok(answer)


HANDLERS: dict[str, Callable[[Any, Any, Any, Any], bool]] = {
    f"UT{i}": globals()[f"_check_UT{i}"] for i in range(40)
}


def verify(task_id: str, pre: Any, post: Any, trace: Any, answer: Any) -> str:
    """Return PASS iff the episode satisfies the specified task."""

    try:
        if not isinstance(task_id, str):
            return FAIL
        handler = HANDLERS.get(task_id)
        if handler is None:
            return FAIL
        return PASS if handler(pre, post, trace, answer) else FAIL
    except Exception:
        return FAIL


__all__ = ["verify", "PASS", "FAIL"]
