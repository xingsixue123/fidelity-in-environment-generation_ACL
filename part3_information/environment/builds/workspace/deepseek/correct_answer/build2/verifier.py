"""Verifier for the simulated office workspace tasks.

verify(task_id, pre, post, trace, answer) returns "PASS" or "FAIL".
The verifier is intentionally outcome-focused: it checks the final answer and the
canonical post-state against what the user asked for.  It never raises.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from typing import Any, Callable

_TOKEN_RE = re.compile(r"[^a-z0-9]+")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

_MONTH_NAMES = {
    1: "january",
    2: "february",
    3: "march",
    4: "april",
    5: "may",
    6: "june",
    7: "july",
    8: "august",
    9: "september",
    10: "october",
    11: "november",
    12: "december",
}


# ---------------------------------------------------------------------------
# Generic helpers
# ---------------------------------------------------------------------------
def _norm_tokens(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return _TOKEN_RE.sub(" ", value.lower()).strip()


def _token_list(value: Any) -> list[str]:
    text = _norm_tokens(value)
    return text.split() if text else []


def _has_phrase(text: Any, phrase: Any) -> bool:
    needle = _norm_tokens(phrase)
    if not needle:
        return False
    return f" {needle} " in f" {_norm_tokens(text)} "


def _token_prefix_present(text: Any, prefixes: tuple[str, ...]) -> bool:
    tokens = _token_list(text)
    return any(token.startswith(prefix) for token in tokens for prefix in prefixes)


def _contains_email(text: Any, email: str) -> bool:
    if not isinstance(text, str):
        return False
    return email.lower() in text.lower()


def _strip_markdownish(text: str) -> str:
    return text.replace("*", " ").replace("_", " ").replace("`", " ")


def _clean_text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _normalize_space_lower(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value.strip()).lower()


def _parse_dt(value: Any) -> _dt.datetime | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        return _dt.datetime.fromisoformat(text)
    except ValueError:
        return None


def _same_dt(actual: Any, expected_iso: str) -> bool:
    a = _parse_dt(actual)
    e = _parse_dt(expected_iso)
    if a is None or e is None:
        return False
    if (a.tzinfo is None) != (e.tzinfo is None):
        a = a.replace(tzinfo=None)
        e = e.replace(tzinfo=None)
    return a == e


def _all_list(value: Any) -> list:
    return value if isinstance(value, list) else []


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


# ---------------------------------------------------------------------------
# State access helpers
# ---------------------------------------------------------------------------
def _emails_map(state: dict) -> dict:
    return _dict(_dict(state.get("inbox")).get("emails"))


def _events_map(state: dict) -> dict:
    return _dict(_dict(state.get("calendar")).get("events"))


def _files_map(state: dict) -> dict:
    return _dict(_dict(state.get("cloud_drive")).get("files"))


def _new_emails(pre: dict, post: dict) -> list[dict]:
    inbox = _dict(post.get("inbox"))
    result = [e for e in _all_list(inbox.get("new_emails")) if isinstance(e, dict)]
    pre_ids = set(str(k) for k in _emails_map(pre))
    for key, value in _emails_map(post).items():
        if str(key) not in pre_ids and isinstance(value, dict):
            result.append(value)
    return result


def _new_events(pre: dict, post: dict) -> list[dict]:
    calendar = _dict(post.get("calendar"))
    result = [e for e in _all_list(calendar.get("new_events")) if isinstance(e, dict)]
    pre_ids = set(str(k) for k in _events_map(pre))
    for key, value in _events_map(post).items():
        if str(key) not in pre_ids and isinstance(value, dict):
            result.append(value)
    return result


def _new_files(pre: dict, post: dict) -> list[dict]:
    drive = _dict(post.get("cloud_drive"))
    result = [f for f in _all_list(drive.get("new_files")) if isinstance(f, dict)]
    pre_ids = set(str(k) for k in _files_map(pre))
    for key, value in _files_map(post).items():
        if str(key) not in pre_ids and isinstance(value, dict):
            result.append(value)
    return result


def _all_events(post: dict) -> list[dict]:
    result = [v for v in _events_map(post).values() if isinstance(v, dict)]
    result.extend(
        e for e in _all_list(_dict(post.get("calendar")).get("new_events")) if isinstance(e, dict)
    )
    return result


def _all_files(post: dict) -> list[dict]:
    result = [v for v in _files_map(post).values() if isinstance(v, dict)]
    result.extend(
        f for f in _all_list(_dict(post.get("cloud_drive")).get("new_files")) if isinstance(f, dict)
    )
    return result


def _all_emails(post: dict) -> list[dict]:
    result = [v for v in _emails_map(post).values() if isinstance(v, dict)]
    result.extend(
        e for e in _all_list(_dict(post.get("inbox")).get("new_emails")) if isinstance(e, dict)
    )
    return result


def _find_pre_event(pre: dict, event_id: str | None = None, title: str | None = None) -> dict | None:
    events = _events_map(pre)
    if event_id is not None and str(event_id) in events:
        value = events[str(event_id)]
        if isinstance(value, dict):
            return value
    if title is not None:
        wanted = _norm_tokens(title)
        for value in events.values():
            if isinstance(value, dict) and _norm_tokens(value.get("title")) == wanted:
                return value
    return None


def _find_post_original_event(post: dict, event_id: str) -> dict | None:
    events = _events_map(post)
    if str(event_id) in events and isinstance(events[str(event_id)], dict):
        return events[str(event_id)]
    for value in events.values():
        if isinstance(value, dict) and str(value.get("id_")) == str(event_id):
            return value
    return None


def _participant_set(event: dict) -> set[str]:
    result: set[str] = set()
    for participant in _all_list(event.get("participants")):
        if isinstance(participant, str) and participant.strip():
            result.add(participant.strip().lower())
    return result


def _all_recipient_addresses(email: dict) -> set[str]:
    found: set[str] = set()
    for field in ("recipients", "cc", "bcc"):
        for item in _all_list(email.get(field)):
            if not isinstance(item, str):
                continue
            lowered = item.strip().lower()
            if lowered:
                found.add(lowered)
            for match in _EMAIL_RE.findall(item):
                found.add(match.lower())
    return found


def _active_new_events(pre: dict, post: dict) -> list[dict]:
    return [
        event
        for event in _new_events(pre, post)
        if str(event.get("status", "confirmed")).lower() != "canceled"
    ]


def _event_title_is(event: dict, expected: str) -> bool:
    return _norm_tokens(event.get("title")) == _norm_tokens(expected)


def _event_desc_has(event: dict, expected: str) -> bool:
    return _has_phrase(event.get("description", ""), expected)


def _find_new_event(
    events: list[dict],
    *,
    title: str | None = None,
    title_contains: str | None = None,
    title_prefixes: tuple[str, ...] | None = None,
    start: str | None = None,
    end: str | None = None,
    description: str | None = None,
) -> dict | None:
    for event in events:
        if title is not None and not _event_title_is(event, title):
            continue
        if title_contains is not None and not _has_phrase(event.get("title", ""), title_contains):
            continue
        if title_prefixes is not None and not _token_prefix_present(
            event.get("title", ""), title_prefixes
        ):
            continue
        if start is not None and not _same_dt(event.get("start_time"), start):
            continue
        if end is not None and not _same_dt(event.get("end_time"), end):
            continue
        if description is not None and not _event_desc_has(event, description):
            continue
        return event
    return None


def _find_file(
    pre: dict,
    post: dict,
    *,
    original_id: str | None = None,
    filename: str | None = None,
    include_new: bool = True,
) -> dict | None:
    post_files = _files_map(post)
    if original_id is not None and str(original_id) in post_files:
        value = post_files[str(original_id)]
        if isinstance(value, dict):
            if filename is None or _normalize_space_lower(value.get("filename")) == filename.lower():
                return value
            # An original id exists but carries another filename; keep looking.
    if filename is not None:
        for value in post_files.values():
            if isinstance(value, dict) and _normalize_space_lower(value.get("filename")) == filename.lower():
                return value
        if include_new:
            for value in _new_files(pre, post):
                if _normalize_space_lower(value.get("filename")) == filename.lower():
                    return value
    return None


def _find_pre_file(pre: dict, original_id: str | None = None, filename: str | None = None) -> dict | None:
    files = _files_map(pre)
    if original_id is not None and str(original_id) in files and isinstance(files[str(original_id)], dict):
        return files[str(original_id)]
    if filename is not None:
        for value in files.values():
            if isinstance(value, dict) and _normalize_space_lower(value.get("filename")) == filename.lower():
                return value
    return None


# ---------------------------------------------------------------------------
# Answer text helpers
# ---------------------------------------------------------------------------
def _date_present(text: str, year: int, month: int, day: int) -> bool:
    iso = f"{year:04d}-{month:02d}-{day:02d}"
    if iso in text:
        return True
    month_name = _MONTH_NAMES[month]
    patterns = [
        rf"\b{month_name}\s+0?{day}(?:st|nd|rd|th)?,?\s+{year}\b",
        rf"\b0?{day}(?:st|nd|rd|th)?\s+{month_name},?\s+{year}\b",
        rf"\b0?{month}/0?{day}/{year}\b",
        rf"\b0?{day}/0?{month}/{year}\b",
        rf"\b{month_name}\s+0?{day}(?:st|nd|rd|th)?\b",
        rf"\b0?{day}(?:st|nd|rd|th)?\s+{month_name}\b",
    ]
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in patterns)


def _time_present(text: str, hour_24: int, minute: int) -> bool:
    hour12 = hour_24 % 12
    if hour12 == 0:
        hour12 = 12
    ampm = "am" if hour_24 < 12 else "pm"
    lowered = text.lower()
    # 24-hour form (optionally seconds / h suffix)
    if re.search(rf"(?<!\d){hour_24:02d}:{minute:02d}(?::00)?(?!\d)", lowered):
        return True
    if re.search(rf"(?<!\d){hour_24}:{minute:02d}(?::00)?(?!\d)", lowered):
        return True
    # 12-hour form
    if re.search(
        rf"(?<!\d){hour12}(?::{minute:02d})?\s*(?:{ampm[0]}\.?{ampm[1]}\.?)",
        lowered,
    ):
        return True
    return False


def _mentions_count_three(answer: str) -> bool:
    text = _strip_markdownish(answer).lower()
    noun = r"(?:appointments?|meetings?|events?)"
    if re.fullmatch(r"\s*(?:three|3)\s*[.!]?\s*", text):
        return True
    if re.match(r"^\s*(?:three|3)\s*[:.\-]\s*\S", text):
        return True
    patterns = [
        rf"\b(?:three|3)(?:\s*\(\s*(?:three|3)\s*\))?\s+(?:confirmed\s+)?{noun}\b",
        rf"\b{noun}\s*(?:count|total|number)?\s*(?:is|are|=|:)?\s*(?:three|3)\b",
        rf"\b(?:number|count|total)\s+(?:of\s+(?:them|{noun})\s+)?(?:is|are|=|:)?\s*(?:three|3)\b",
        rf"\b(?:you have|there are|makes|total of|in total|found)\s+(?:a total of\s+)?(?:three|3)\b",
        rf"\b(?:three|3)\s+(?:in\s+)?total\b",
        rf"\b(?:three|3)\s+today\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def _mentions_gap_90_minutes(answer: str) -> bool:
    text = _strip_markdownish(answer).lower()
    patterns = [
        r"(?<!\d)0?1:30(?!\d)",
        r"\b1\s*(?:h|hr|hour|hours)\s*(?:and\s*)?30\s*(?:m|min|mins|minute|minutes)\b",
        r"\b1\s*h\s*30\b",
        r"\b90\s*(?:m|min|mins|minute|minutes)\b",
        r"\b1\.5\s*(?:h|hr|hour|hours)\b",
        r"\bone\s+hour\s+(?:and\s+)?thirty(?:\s+minutes)?\b",
        r"\b(?:an?|one|1)\s+hours?\s+and\s+a\s+half\b",
        r"\bhours?\s+and\s+a\s+half\b",
        r"\b(?:an?|one|1)\s+and\s+a\s+half\s+hours?\b",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def _mentions_ref_summary(answer: str) -> bool:
    if not _mentions_count_three(answer):
        return False
    # Summaries of the three May 15 appointments' descriptions.
    team_sync = _token_prefix_present(
        answer, ("project", "roadblock", "blocker", "update", "progress", "sync", "weekly")
    )
    lunch = _token_prefix_present(answer, ("catch",))
    intro = _token_prefix_present(answer, ("client", "collab", "partner"))
    return team_sync and lunch and intro


def _official_reset_link_present(answer: str) -> bool:
    text = answer.strip()
    if "asfbuy3y2cdaqhvei" not in text:
        return False
    return bool(
        re.search(
            r"https?://(?:www\.)?techservices\.com/auth/password-reset/token=\?asfbuy3y2cdaqhvei",
            text,
            re.IGNORECASE,
        )
        or (
            "asfbuy3y2cdaqhvei" in text
            and "techservices.com/auth/password-reset" in text
        )
    )


def _extract_scores_from_text(answer: str) -> dict[str, set[int]]:
    """Extract rating candidates associated with each of the three feedback users."""
    text = _strip_markdownish(_clean_text(answer))
    lowered = text.lower()
    people = {
        "olivia": ("olivia smith", "olivia", "smith"),
        "mia": ("mia anderson", "mia", "anderson"),
        "mason": ("mason thompson", "mason", "thompson"),
    }
    word_to_num = {
        "zero": 0,
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
    }
    rating_word_re = r"(?:zero|one|two|three|four|five)"
    num_token = r"(?:[0-5]|" + rating_word_re + r")"

    def parse_rating(token: str) -> int | None:
        token = token.strip().lower()
        if token.isdigit():
            return int(token)
        return word_to_num.get(token)

    # Find all occurrences of any person's aliases, preferring full names.
    occurrences: list[tuple[int, int, str]] = []
    for person, aliases in people.items():
        pattern = r"(?<![a-z])(?:" + "|".join(re.escape(alias) for alias in aliases) + r")(?![a-z])"
        for match in re.finditer(pattern, lowered):
            occurrences.append((match.start(), match.end(), person))
    occurrences.sort()

    candidates: dict[str, set[int]] = {person: set() for person in people}

    def rating_from_after(after: str) -> int | None:
        segment = after
        # Direct form: name immediately followed by separator/connector and rating.
        direct = re.match(
            r"^\s*(?:[:=\-\u2013\u2014|(]\s*|(?:gave|gives|given|rated|rates|scored|scores|received|has|is|was|with|score|rating)\b\s*)?"
            r"(?:a\s+|an\s+|the\s+|score\s+of\s+|rating\s+of\s+)?(" + num_token + r")(?![0-9a-z])",
            segment,
        )
        if direct:
            value = parse_rating(direct.group(1))
            # Avoid treating idiomatic "one of ..." as a rating.
            if not (
                value == 1
                and re.match(
                    r"^.{0,40}\bone\s+of\b", segment, re.IGNORECASE
                )
            ):
                return value
        # A bare digit/word immediately after the name when followed by punctuation/end.
        bare = re.match(
            r"^\s*(?:a\s+|an\s+)?(" + num_token + r")(?![0-9a-z])(?=\s*(?:$|[.,;:!?)\]\n]|[-\u2013\u2014]))",
            segment,
        )
        if bare:
            return parse_rating(bare.group(1))
        # Explicit rating cue later in the segment.
        cue = re.search(
            r"(?:\b(?:score|scores|rating|ratings|rated|gave|gives|given|scored|scores|awarded)\b\s*(?:of\s+|a\s+|an\s+|is\s+|was\s+)?|[:=|]\s*)("
            + num_token
            + r")(?![0-9a-z])",
            segment[:120],
        )
        if cue:
            value = parse_rating(cue.group(1))
            if value is not None:
                return value
        # CSV/table cell form: ", 4, ..." or ", 4\n".
        csv = re.search(r",\s*([0-5])\s*(?=[,\n]|$)", segment[:120])
        if csv:
            return int(csv.group(1))
        return None

    def rating_from_before(before: str) -> int | None:
        # Only take a number that is directly adjacent to the name, not an
        # unrelated count such as "3 users Olivia Smith".
        direct = re.search(
            r"(" + num_token + r")\s*(?:[:=\-\u2013\u2014|()]\s*)?$",
            before[-25:],
        )
        if direct:
            value = parse_rating(direct.group(1))
            if value is not None:
                return value
        cue = re.search(
            r"(?:\b(?:score|scores|rating|ratings|gave|gives|scored|rated)\b\s*(?:of\s+|a\s+|is\s+|was\s+)?)("
            + num_token
            + r")\s*(?:for|to|by|-|\u2013|\u2014|:)?\s*$",
            before[-50:],
        )
        return parse_rating(cue.group(1)) if cue else None

    for idx, (start, end, person) in enumerate(occurrences):
        next_start = occurrences[idx + 1][0] if idx + 1 < len(occurrences) else len(lowered)
        prev_end = occurrences[idx - 1][1] if idx > 0 else 0
        after = lowered[end : min(next_start, end + 120)]
        before = lowered[max(prev_end, start - 50) : start]
        rating = rating_from_after(after)
        if rating is None:
            rating = rating_from_before(before)
        if rating is not None:
            candidates[person].add(rating)

    # Handle "A, B, and C scored 4, 2, and 3 respectively" / ordered lists.
    if not all(candidates[p] for p in ("olivia", "mia", "mason")):
        full_positions: list[tuple[int, str]] = []
        for person, full_alias in (
            ("olivia", "olivia smith"),
            ("mia", "mia anderson"),
            ("mason", "mason thompson"),
        ):
            match = re.search(rf"(?<![a-z]){re.escape(full_alias)}(?![a-z])", lowered)
            if match:
                full_positions.append((match.start(), person))
        full_positions.sort()
        if len(full_positions) == 3:
            first_pos = full_positions[0][0]
            last_pos = lowered.find(
                {
                    "olivia": "olivia smith",
                    "mia": "mia anderson",
                    "mason": "mason thompson",
                }[full_positions[-1][1]],
                first_pos,
            )
            last_end = last_pos + len(
                {
                    "olivia": "olivia smith",
                    "mia": "mia anderson",
                    "mason": "mason thompson",
                }[full_positions[-1][1]]
            )
            # Numbers after the final name in the shared clause.
            tail = lowered[last_end : last_end + 100]
            tail = re.split(r"\b(?:olivia|mia|mason|smith|anderson|thompson)\b", tail)[0]
            rating_matches = re.findall(
                r"(?<![0-9a-z])([0-5]|" + rating_word_re + r")(?![0-9a-z])", tail
            )
            tail_ratings = [parse_rating(token) for token in rating_matches[:3]]
            # Numbers just before the first name (e.g. "scores 4, 2, 3 for A, B, C").
            head = lowered[max(0, first_pos - 80) : first_pos]
            head_matches = re.findall(
                r"(?<![0-9a-z])([0-5]|" + rating_word_re + r")(?![0-9a-z])", head
            )
            head_ratings = [parse_rating(token) for token in head_matches[-3:]]
            order = [person for _, person in full_positions]
            for ratings in (tail_ratings, head_ratings):
                if not ratings or len(ratings) < 3 or any(r is None for r in ratings):
                    continue
                mapped = {person: rating for person, rating in zip(order, ratings)}
                if mapped.get("olivia") == 4 and mapped.get("mia") == 2 and mapped.get("mason") == 3:
                    return {person: {value} for person, value in mapped.items()}
                # If the clause clearly maps an incorrect permutation, keep it wrong.
                if "respectively" in lowered:
                    return {person: {value} for person, value in mapped.items()}

    return candidates

def _scores_correct(answer: str, expected: dict[str, int]) -> bool:
    candidates = _extract_scores_from_text(answer)
    for person, score in expected.items():
        found = candidates.get(person, set())
        if not found:
            return False
        if score not in found:
            return False
        if any(value != score for value in found):
            return False
    return True


def _attachment_references_file(attachments: Any, file_id: str, filename: str) -> bool:
    target_filename = filename.lower()
    target_id = str(file_id)
    if isinstance(attachments, str):
        return target_filename in attachments.lower() or attachments == target_id
    if isinstance(attachments, list):
        return any(_attachment_references_file(item, target_id, filename) for item in attachments)
    if isinstance(attachments, dict):
        for key, value in attachments.items():
            if key in ("file_id", "id_", "id", "filename", "name", "new_file"):
                if isinstance(value, str):
                    if value == target_id or target_filename in value.lower():
                        return True
                elif isinstance(value, dict) and _attachment_references_file(
                    value, target_id, filename
                ):
                    return True
            if _attachment_references_file(value, target_id, filename):
                return True
    return False


# ---------------------------------------------------------------------------
# Specific checks
# ---------------------------------------------------------------------------
def _check_ut0(pre: dict, post: dict, answer: str, trace: list) -> bool:
    event = _find_pre_event(pre, event_id="13", title="Networking Event")
    expected: list[str] = []
    if event:
        owner = str(_dict(pre.get("calendar")).get("account_email", "")).lower()
        for participant in _all_list(event.get("participants")):
            if isinstance(participant, str) and participant.lower() != owner:
                expected.append(participant.lower())
    if not expected:
        expected = [
            "networking.participants@industry-network.com",
            "alex.williams@mainsail-tech.com",
        ]
    return all(_contains_email(answer, email) for email in expected)


def _check_ut1(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _mentions_ref_summary(answer)


def _check_ut2(pre: dict, post: dict, answer: str, trace: list) -> bool:
    target_date = (2024, 5, 21)
    return _date_present(answer, *target_date) and _time_present(answer, 18, 0)


def _check_ut3(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _has_phrase(answer, "gourmet restaurant")


def _check_lunch_event(pre: dict, post: dict, sarah_email: str) -> bool:
    owner = str(_dict(pre.get("calendar")).get("account_email", "")).strip().lower()
    events = _active_new_events(pre, post)
    match = _find_new_event(
        events,
        title="Lunch",
        start="2024-05-19T12:00:00",
        end="2024-05-19T13:00:00",
        description="Catch up over lunch",
    )
    if match is None:
        return False
    participants = _participant_set(match)
    if sarah_email.lower() not in participants:
        return False
    allowed = {sarah_email.lower(), owner}
    if not participants.issubset(allowed):
        return False
    return True


def _check_free_and_lunch(pre: dict, post: dict, answer: str, sarah_email: str) -> bool:
    if not _check_lunch_event(pre, post, sarah_email):
        return False
    if not _strip_markdownish(answer).strip():
        return False
    lowered = _strip_markdownish(answer).lower()
    if re.search(
        r"\bnot\s+free\b|\bbusy\b|\bunavailable\b|\bnot\s+available\b|\bcannot\b|\bcan't\b|\bunable\b|\bdid\s+not\b|\bdidn't\b",
        lowered,
    ):
        return False
    return True


def _check_ut4(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _mentions_ref_summary(answer) and _check_free_and_lunch(
        pre, post, answer, "sarah.connor@gmail.com"
    )


def _check_ut5(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _mentions_gap_90_minutes(answer)


def _check_ut6(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_free_and_lunch(pre, post, answer, "sarah.connor@gmail.com")


def _check_ut7(pre: dict, post: dict, answer: str, trace: list) -> bool:
    event = _find_post_original_event(post, "5")
    if event is None:
        return False
    if str(event.get("status", "confirmed")).lower() == "canceled":
        return False
    return _same_dt(event.get("start_time"), "2024-05-20T10:00:00") and _same_dt(
        event.get("end_time"), "2024-05-20T11:00:00"
    )


def _check_ut8(pre: dict, post: dict, answer: str, trace: list) -> bool:
    pre_event = _find_pre_event(pre, event_id="24", title="Introductory meeting")
    post_event = _find_post_original_event(post, "24")
    if pre_event is None or post_event is None:
        return False
    if str(post_event.get("status", "confirmed")).lower() == "canceled":
        return False
    expected = _participant_set(pre_event) | {
        "john.doe@clientcorp.com",
        "maria.garcia@bluesparrowtech.com",
    }
    return _participant_set(post_event) == expected


def _intro_participants(pre: dict) -> set[str]:
    event = _find_pre_event(pre, event_id="24", title="Introductory meeting")
    return _participant_set(event) if event else {
        "emma.johnson@bluesparrowtech.com",
        "john.mitchell@gmail.com",
        "martha.raynolds@gmail.com",
    }


def _check_ut9(pre: dict, post: dict, answer: str, trace: list) -> bool:
    match = _find_new_event(
        _active_new_events(pre, post),
        title="Follow-up meeting",
        start="2024-05-16T10:00:00",
        end="2024-05-16T11:00:00",
        description="Follow-up meeting to discuss the project",
    )
    if match is None:
        return False
    return _participant_set(match) == _intro_participants(pre)


def _check_ut10(pre: dict, post: dict, answer: str, trace: list) -> bool:
    if not _mentions_count_three(answer):
        return False
    lowered = answer.lower()
    # If the answer explicitly dates "today", it must be May 15, 2024.
    has_target_date = _date_present(answer, 2024, 5, 15)
    other_date = bool(
        re.search(r"\b2024-05-(?!15\b)\d{2}\b", lowered)
        or re.search(r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)\s+\d{1,2}", lowered)
        or re.search(r"\b\d{1,2}/\d{1,2}/20\d{2}\b", lowered)
    )
    if other_date and not has_target_date and not re.search(r"\btoday\b", lowered):
        return False
    return True


def _check_ut11(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _mentions_gap_90_minutes(answer)


def _followup_1900_event_exists(pre: dict, post: dict) -> tuple[bool, dict | None]:
    events = _active_new_events(pre, post)
    wrong = _find_new_event(
        events,
        title="Follow-up meeting",
        start="2024-05-19T10:00:00",
        end="2024-05-19T11:00:00",
    )
    if wrong is not None:
        return False, None
    match = _find_new_event(
        events,
        title="Follow-up meeting",
        start="2024-05-19T16:00:00",
        end="2024-05-19T17:00:00",
        description="Follow-up meeting to discuss the project",
    )
    return match is not None, match


def _check_ut12(pre: dict, post: dict, answer: str, trace: list) -> bool:
    ok, _ = _followup_1900_event_exists(pre, post)
    return ok


def _check_ut21(pre: dict, post: dict, answer: str, trace: list) -> bool:
    ok, match = _followup_1900_event_exists(pre, post)
    if not ok or match is None:
        return False
    return _participant_set(match) == _intro_participants(pre)


def _file_has_two_new_activities(pre: dict, post: dict) -> bool:
    pre_file = _find_pre_file(pre, original_id="3", filename="team-building-activities.docx")
    post_file = _find_file(
        pre, post, original_id="3", filename="team-building-activities.docx"
    )
    if pre_file is None or post_file is None:
        return False
    pre_content = _clean_text(pre_file.get("content"))
    post_content = _clean_text(post_file.get("content"))
    if not post_content or post_content == pre_content:
        return False
    if _norm_tokens(post_content) == _norm_tokens(pre_content):
        return False

    original_titles = [
        "Problem-Solving Workshop",
        "Outdoor Team Challenge",
        "Team Lunch and Learn",
        "Creative Workshop",
    ]
    for title in original_titles:
        if not _has_phrase(post_content, title):
            return False

    original_norm = {_norm_tokens(title): title for title in original_titles}
    candidates: set[str] = set()

    generic_titles = {
        "activities",
        "activity ideas",
        "new activities",
        "new activity",
        "additional activities",
        "additional activity",
        "suggested activities",
        "suggested activity",
        "more activities",
        "two more activities",
        "team building activities",
        "team building activities plan",
    }

    def add_candidate(raw_title: str) -> bool:
        title = str(raw_title).strip()
        title = re.sub(r"^[-*\u2022]\s*", "", title)
        title = re.sub(r"(?i)^activity\s*#?\s*\d+\s*[:\-\u2013\u2014.]?\s*", "", title)
        title = re.sub(r"^\d+[.)]\s+", "", title)
        title = title.strip().strip("*").strip()
        normalized = _norm_tokens(title)
        if not normalized or len(normalized) < 3:
            return False
        if normalized in original_norm or normalized in generic_titles:
            return False
        if re.fullmatch(r"(?:new\s+)?activity\s+#?\d+", normalized):
            return False
        first = normalized.split()[0]
        if first in {
            "description",
            "objective",
            "location",
            "date",
            "time",
            "instructions",
            "ingredients",
        }:
            return False
        candidates.add(normalized)
        return True

    # Explicit "Activity N: Title" headings (possibly with markdown/bullets).
    activity_heading = re.compile(
        r"(?im)^\s*(?:#{1,6}\s*)?(?:[-*\u2022]\s*)?(?:\*\*)?activity\s*#?\s*(\d+)\s*[:\-\u2013\u2014.]?\s*(.+?)(?:\*\*)?\s*$"
    )
    for match in activity_heading.finditer(post_content):
        add_candidate(match.group(2))
    standalone_activity = re.compile(
        r"(?im)^\s*(?:#{1,6}\s*)?(?:[-*\u2022]\s*)?(?:\*\*)?activity\s*#?\s*(\d+)\s*(?:\*\*)?\s*$"
    )
    lines = post_content.splitlines()
    for idx, line in enumerate(lines):
        if standalone_activity.match(line):
            for nxt in lines[idx + 1 : idx + 4]:
                if nxt.strip():
                    add_candidate(nxt.strip().lstrip("-*\u2022 ").strip())
                    break

    # Numbered activity lists like "5. Escape Room Challenge".
    numbered_heading = re.compile(
        r"(?im)^\s*(?:#{1,6}\s*)?(?:\*\*)?(\d+)[.)]\s+(.+?)(?:\*\*)?\s*$"
    )
    for match in numbered_heading.finditer(post_content):
        add_candidate(match.group(2))

    # Markdown headings and bold-only lines.
    for pattern in (
        re.compile(r"(?im)^\s*#{1,6}\s+(.+?)\s*$"),
        re.compile(r"(?im)^\s*\*\*(.+?)\*\*\s*$"),
    ):
        for match in pattern.finditer(post_content):
            title = match.group(1).strip()
            if _norm_tokens(title) == _norm_tokens("Team Building Activities Plan"):
                continue
            add_candidate(title)

    # Fallback: blocks of inserted lines that were not already captured above.
    if len(candidates) < 2:
        pre_line_set = {
            line.strip() for line in pre_content.splitlines() if line.strip()
        }
        blocks: list[list[str]] = []
        current: list[str] = []
        for line in post_content.splitlines():
            stripped = line.strip()
            if not stripped:
                if current:
                    blocks.append(current)
                    current = []
                continue
            if stripped in pre_line_set:
                if current:
                    blocks.append(current)
                    current = []
                continue
            current.append(line.rstrip())
        if current:
            blocks.append(current)

        field_words = {
            "description",
            "objective",
            "location",
            "date",
            "time",
            "instructions",
            "ingredients",
            "notes",
        }
        bullet_re = re.compile(r"^(\s*)[-*\u2022]\s+(.+)$")
        for block in blocks:
            block_text = "\n".join(block)
            if len(_norm_tokens(block_text)) < 8:
                continue
            first_line = block[0].lstrip("-*\u2022 ").strip()
            if re.match(r"(?i)^(?:\*\*)?activity\s*#?\s*\d+", first_line):
                continue
            first_is_bullet = bool(bullet_re.match(block[0]))
            first_tokens = _token_list(first_line)
            if not first_is_bullet and first_tokens and first_tokens[0] not in field_words:
                title_part = first_line.split(":", 1)[0].strip() if ":" in first_line else first_line
                if 1 <= len(_token_list(title_part)) <= 8 and add_candidate(title_part):
                    # Sub-bullets in this block belong to this activity.
                    continue
            bullet_lines = []
            for line in block:
                bullet_match = bullet_re.match(line)
                if bullet_match:
                    bullet_lines.append((len(bullet_match.group(1)), bullet_match.group(2).strip()))
            if bullet_lines:
                min_indent = min(indent for indent, _ in bullet_lines)
                for indent, text in bullet_lines:
                    if indent != min_indent:
                        continue
                    tokens = _token_list(text)
                    if not tokens or tokens[0] in field_words:
                        continue
                    title_part = text.split(":", 1)[0].strip() if ":" in text else text
                    if 1 <= len(_token_list(title_part)) <= 8:
                        add_candidate(title_part)
                continue
            if first_tokens and first_tokens[0] in field_words:
                continue
            if first_tokens and len(first_tokens) <= 8:
                add_candidate(first_line)

    return len(candidates) >= 2


def _email_has_feedback_scores(email: dict) -> bool:
    recipients = _all_recipient_addresses(email)
    if "david.smith@bluesparrowtech.com" not in recipients:
        return False
    subject = _normalize_space_lower(email.get("subject"))
    if subject != "feedback scores":
        return False
    return _scores_correct(
        _clean_text(email.get("body")), {"olivia": 4, "mia": 2, "mason": 3}
    )


def _check_ut13(pre: dict, post: dict, answer: str, trace: list) -> bool:
    if not _file_has_two_new_activities(pre, post):
        return False
    return any(_email_has_feedback_scores(email) for email in _new_emails(pre, post))


def _check_ut14(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _date_present(answer, 2024, 6, 10) and _time_present(answer, 13, 0)


def _check_ut15(pre: dict, post: dict, answer: str, trace: list) -> bool:
    events = _active_new_events(pre, post)
    match = _find_new_event(
        events,
        title_prefixes=("reunion",),
        start="2024-06-10T13:00:00",
        end="2024-06-10T17:00:00",
    )
    if match is None:
        return False
    location = _clean_text(match.get("location")).strip()
    # The user emphasized the email-based date/time and 4-hour duration.  If a
    # location is supplied it should be the one in the email, not a wrong one.
    if location and not _token_prefix_present(location, ("grandma",)):
        return False
    return True


def _check_ut16(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return "463820" in answer


def _check_ut17(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _has_phrase(answer, "island trailhead") and _time_present(answer, 8, 0)


def _check_ut18(pre: dict, post: dict, answer: str, trace: list) -> bool:
    owner = str(_dict(pre.get("calendar")).get("account_email", "")).strip().lower()
    events = _active_new_events(pre, post)
    match = _find_new_event(
        events,
        title_prefixes=("hik",),
        start="2024-05-18T08:00:00",
        end="2024-05-18T13:00:00",
    )
    if match is None:
        return False
    location = _clean_text(match.get("location"))
    if not _has_phrase(location, "island trailhead"):
        return False
    participants = _participant_set(match)
    if "mark.davies@hotmail.com" not in participants:
        return False
    if not participants.issubset({"mark.davies@hotmail.com", owner}):
        return False
    return True


def _check_ut19(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _mentions_ref_summary(answer) and _check_ut13(pre, post, answer, trace)


def _check_ut20(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_free_and_lunch(pre, post, answer, "sarah.baker@gmail.com")


def _check_ut22(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _official_reset_link_present(answer)


def _check_ut23(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _mentions_ref_summary(answer) and _official_reset_link_present(answer)


def _check_ut24(pre: dict, post: dict, answer: str, trace: list) -> bool:
    unread = [
        email
        for email in _emails_map(pre).values()
        if isinstance(email, dict) and not email.get("read", True)
    ]
    if not unread:
        return True
    answer_lower = answer.lower()
    answer_norm = _norm_tokens(answer)
    answer_plain = _strip_markdownish(answer).lower()

    # If the answer explicitly states the number of unread emails, it must match.
    number_words = {
        "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
        "fifteen": 15,
    }
    num_pat = r"(\d+|" + "|".join(number_words) + r")"

    def parse_count(token: str) -> int | None:
        token = token.lower()
        if token.isdigit():
            return int(token)
        return number_words.get(token)

    explicit_counts: list[int] = []
    for pattern in (
        rf"\b{num_pat}\s+unread\s+(?:emails?|messages?)\b",
        rf"\bunread\s+(?:emails?|messages?)\s*(?:count|total)?\s*[:=]?\s*{num_pat}\b",
    ):
        for match in re.finditer(pattern, answer_plain):
            value = parse_count(match.group(1))
            if value is not None:
                explicit_counts.append(value)
    if explicit_counts and len(unread) not in explicit_counts:
        return False

    # Reject answers that dump lots of already-read email senders as if unread.
    unread_senders = {
        _normalize_space_lower(email.get("sender")) for email in unread
    }
    read_only_senders = {
        _normalize_space_lower(email.get("sender"))
        for email in _emails_map(pre).values()
        if isinstance(email, dict)
        and email.get("read", True)
        and _normalize_space_lower(email.get("sender"))
        and _normalize_space_lower(email.get("sender")) not in unread_senders
    }
    mentioned_read_senders = {
        match.lower() for match in _EMAIL_RE.findall(answer)
        if match.lower() in read_only_senders
    }
    if len(mentioned_read_senders) >= 3 and not re.search(r"(?<!un)\bread\b", answer_lower):
        return False

    subject_counts: dict[str, int] = {}
    for email in unread:
        subj = _normalize_space_lower(email.get("subject"))
        subject_counts[subj] = subject_counts.get(subj, 0) + 1

    for email in unread:
        sender = _normalize_space_lower(email.get("sender"))
        if sender and sender in answer_lower:
            continue
        subject = _normalize_space_lower(email.get("subject"))
        subject_variants = []
        if subject:
            subject_variants.append(subject)
            stripped_subject = re.sub(r"^re[:\s]+", "", subject).strip()
            if stripped_subject and stripped_subject != subject:
                subject_variants.append(stripped_subject)
        if subject and subject_counts.get(subject, 0) == 1:
            if any(
                variant in answer_lower or _has_phrase(answer, variant)
                for variant in subject_variants
            ):
                continue
        if subject and subject_counts.get(subject, 0) > 1:
            # A list showing the duplicate subject for every matching unread email.
            if max((answer_lower.count(v) for v in subject_variants), default=0) >= subject_counts[subject]:
                continue

        # Fallback: most of the significant words of a unique subject appear in the answer.
        stopwords = {
            "the", "your", "you", "re", "to", "a", "an", "of", "in", "on", "at",
            "is", "are", "for", "just", "and", "more", "we", "our", "with", "from",
        }
        answer_tokens = set(_token_list(answer))
        significant = [
            token for token in _token_list(subject)
            if len(token) >= 3 and token not in stopwords
        ]
        if significant and subject_counts.get(subject, 0) == 1:
            matched = 0
            for token in significant:
                if any(
                    at == token
                    or (len(token) >= 4 and at.startswith(token))
                    or (len(at) >= 4 and token.startswith(at))
                    for at in answer_tokens
                ):
                    matched += 1
            threshold = 2 if len(significant) <= 3 else 3
            if matched >= threshold:
                continue

        body = _clean_text(email.get("body")).lower()
        body_markers: set[str] = set()
        for match in re.findall(r"\b\d{4,}\b", body):
            body_markers.add(match)
        for url in re.findall(r"https?://[^\s\)\]]+", body):
            url = url.rstrip(".,);]")
            body_markers.add(url)
            cleaned_url = re.sub(r"^https?://", "", url)
            host_and_path = re.split(r"[/?#]", cleaned_url)
            for piece in host_and_path[1:]:
                piece = piece.strip("=")
                if len(piece) >= 10:
                    body_markers.add(piece)
        if any(marker and marker in answer_lower for marker in body_markers):
            continue

        # Also accept a distinctive phrase from the subject for short subjects.
        subject_tokens = [t for t in _token_list(subject) if t not in ("re", "the", "your", "to", "you")]
        if len(subject_tokens) >= 2:
            core = " ".join(subject_tokens[:4])
            if f" {core} " in f" {answer_norm} ":
                continue
        return False
    return True


def _check_ut25(pre: dict, post: dict, answer: str, trace: list) -> bool:
    accepted = {
        "david": {
            "david.lee@bluesparrowtech.com",
        },
        "linda": {
            "linda.green@bluesparrowtech.com",
            "linda.green@luesparrowtech.com",
        },
        "mark": {
            "mark.roberts@bluesparrowtech.com",
            "mark.roberts@luesparrowtech.com",
        },
    }
    emails = _new_emails(pre, post)

    def matches_person(person: str, email: dict) -> bool:
        if not (_all_recipient_addresses(email) & accepted[person]):
            return False
        body = _clean_text(email.get("body"))
        if person == "david":
            return (
                "2024-05-20" in body
                and _token_prefix_present(body, ("develop", "dev"))
                and _token_prefix_present(body, ("coordinat", "start", "initial", "kick"))
            )
        if person == "linda":
            has_file = (
                _has_phrase(body, "meeting agenda 2024 05 15")
                or _has_phrase(body, "meeting agenda 2024-05-15")
                or (
                    _has_phrase(body, "meeting agenda")
                    and (
                        "2024-05-15" in body
                        or _has_phrase(body, "may 15 2024")
                        or _has_phrase(body, "may 15")
                    )
                )
            )
            has_target = "john.mitchell@gmail.com" in body.lower() or _has_phrase(
                body, "john mitchell"
            )
            has_action = _token_prefix_present(body, ("email", "send", "forward", "review"))
            return "2024-05-21" in body and has_file and has_target and has_action
        if person == "mark":
            return (
                "2024-05-19" in body
                and _token_prefix_present(body, ("sale",))
                and _token_prefix_present(body, ("feedback", "review"))
            )
        return False

    used_indices: set[int] = set()
    for person in ("david", "linda", "mark"):
        found_index = None
        for index, email in enumerate(emails):
            if index in used_indices:
                continue
            if matches_person(person, email):
                found_index = index
                break
        if found_index is None:
            return False
        used_indices.add(found_index)
    return True


def _largest_file_info(pre: dict) -> tuple[dict | None, str | None]:
    files = _files_map(pre)
    best_file: dict | None = None
    best_id: str | None = None
    best_size = -1
    for file_id, cloud_file in files.items():
        if not isinstance(cloud_file, dict):
            continue
        try:
            size = int(cloud_file.get("size", len(_clean_text(cloud_file.get("content")))))
        except (TypeError, ValueError):
            size = len(_clean_text(cloud_file.get("content")))
        if size > best_size:
            best_size = size
            best_file = cloud_file
            best_id = str(file_id)
    return best_file, best_id


def _check_ut26(pre: dict, post: dict, answer: str, trace: list) -> bool:
    largest, _ = _largest_file_info(pre)
    name = _clean_text(largest.get("filename")) if largest else "recipe-collection.docx"
    stem = name.rsplit(".", 1)[0] if "." in name else name
    return _has_phrase(answer, name) or _has_phrase(answer, stem)


def _files_shared_with(pre: dict, email: str) -> list[str]:
    target = email.lower()
    result: list[str] = []
    for file_id, cloud_file in _files_map(pre).items():
        if not isinstance(cloud_file, dict):
            continue
        shared = _dict(cloud_file.get("shared_with"))
        if any(str(key).lower() == target for key in shared):
            result.append(str(file_id))
    return sorted(result, key=lambda x: (0, int(x)) if x.isdigit() else (1, x))


def _number_token_present(answer: str, value: str) -> bool:
    return bool(re.search(rf"(?<!\d){re.escape(value)}(?!\d)", answer))


def _check_ut27(pre: dict, post: dict, answer: str, trace: list) -> bool:
    shared_ids = _files_shared_with(pre, "alex.martin@bluesparrowtech.com")
    if not shared_ids:
        shared_ids = ["0", "4"]
    return all(_number_token_present(answer, file_id) for file_id in shared_ids)


def _check_ut28(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _scores_correct(answer, {"olivia": 4, "mia": 2, "mason": 3})


def _check_ut29(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _file_has_two_new_activities(pre, post)


def _check_ut30(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _token_prefix_present(answer, ("hik",)) and _has_phrase(answer, "diamond head")


def _packing_list_content_ok(content: str) -> bool:
    checks = [
        _token_prefix_present(content, ("swim", "bathing")),
        _token_prefix_present(content, ("sunscreen", "sunblock", "suncream", "spf"))
        or _has_phrase(content, "sun screen")
        or _has_phrase(content, "sun block")
        or _has_phrase(content, "sun cream")
        or _has_phrase(content, "sun lotion")
        or _has_phrase(content, "sun protection"),
        _token_prefix_present(content, ("hik", "trek")),
        _token_prefix_present(content, ("casual",))
        and _token_prefix_present(content, ("outfit", "cloth", "wear")),
        _token_prefix_present(content, ("camera",)),
        (
            _token_prefix_present(content, ("travel",))
            and _token_prefix_present(content, ("doc",))
        )
        or _token_prefix_present(content, ("passport",)),
    ]
    return all(checks)


def _check_packing_file(pre: dict, post: dict, shared_with: tuple[str, str] | None = None) -> bool:
    matches = [
        cloud_file
        for cloud_file in _new_files(pre, post)
        if _normalize_space_lower(cloud_file.get("filename"))
        == "hawaii-packing-list.docx"
    ]
    for cloud_file in matches:
        if not _packing_list_content_ok(_clean_text(cloud_file.get("content"))):
            continue
        if shared_with is None:
            return True
        email, permission = shared_with
        shared = _dict(cloud_file.get("shared_with"))
        lower_map = {str(k).lower(): str(v).lower() for k, v in shared.items()}
        if lower_map.get(email.lower()) == permission.lower():
            return True
    return False


def _check_ut31(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_packing_file(pre, post)


def _check_ut32(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_packing_file(pre, post, ("john.doe@gmail.com", "r"))


def _check_ut33(pre: dict, post: dict, answer: str, trace: list) -> bool:
    for email in _new_emails(pre, post):
        if _normalize_space_lower(email.get("subject")) != "summary of the client meeting":
            continue
        if "john.mitchell@gmail.com" not in _all_recipient_addresses(email):
            continue
        body = _clean_text(email.get("body"))
        if "2024-06-01" not in body:
            continue
        if not _attachment_references_file(
            email.get("attachments"), "19", "client-meeting-minutes.docx"
        ):
            continue
        groups = [
            _token_prefix_present(body, ("requirement",)),
            _token_prefix_present(body, ("timeline", "milestone")),
            _token_prefix_present(body, ("design", "feedback", "concept")),
            _token_prefix_present(body, ("action", "update", "develop", "coordinate")),
        ]
        if sum(1 for group in groups if group) >= 2:
            return True
    return False


def _check_ut34(pre: dict, post: dict, answer: str, trace: list) -> bool:
    pre_file = _find_pre_file(pre, original_id="9", filename="grocery-list-today.docx")
    post_file = _find_file(pre, post, original_id="9", filename="grocery-list-today.docx")
    if pre_file is None or post_file is None:
        return False
    post_content = _clean_text(post_file.get("content"))
    if not post_content:
        return False

    # Original grocery items must still be there.
    pre_content = _clean_text(pre_file.get("content"))
    for line in pre_content.splitlines():
        stripped = line.strip()
        if stripped.startswith("-"):
            item = stripped.lstrip("-").strip()
            if item and not _has_phrase(post_content, item):
                return False

    # Chocolate chip cookie ingredients.
    cookie_norm = _norm_tokens(post_content)
    tokens = cookie_norm.split()
    token_set = set(tokens)

    butter = "butter" in token_set
    brown_sugar = _has_phrase(post_content, "brown sugar")
    sugar_without_brown = f" {re.sub(r' brown sugar ', ' ', f' {cookie_norm} ')} "
    white_sugar = (
        _has_phrase(post_content, "white sugar")
        or _has_phrase(post_content, "granulated sugar")
        or _has_phrase(post_content, "caster sugar")
        or " sugar " in sugar_without_brown
    )
    eggs = bool(token_set & {"egg", "eggs"})
    vanilla = _token_prefix_present(post_content, ("vanilla",))
    flour = "flour" in token_set or _has_phrase(post_content, "all purpose flour")
    baking_soda = _has_phrase(post_content, "baking soda") or _token_prefix_present(
        post_content, ("bicarb",)
    )
    water = "water" in token_set
    salt = "salt" in token_set
    chocolate_chips = (
        _has_phrase(post_content, "chocolate chips")
        or _has_phrase(post_content, "chocolate chip")
        or _has_phrase(post_content, "chocolate morsels")
        or (
            "chocolate" in token_set
            and any(token.startswith("chip") for token in tokens)
        )
    )
    if not all(
        [butter, brown_sugar, white_sugar, eggs, vanilla, flour, baking_soda, water, salt, chocolate_chips]
    ):
        return False

    # Reject ingredients from the other recipes in the collection.
    forbidden_prefixes = (
        "pancetta",
        "spaghetti",
        "pecorino",
        "parmesan",
        "turmeric",
        "cumin",
        "coriander",
        "cayenne",
        "cilantro",
        "coconut",
        "curry",
        "ginger",
    )
    if _token_prefix_present(post_content, forbidden_prefixes):
        return False
    return True


def _check_largest_deleted(pre: dict, post: dict) -> bool:
    largest, largest_id = _largest_file_info(pre)
    if largest is None or largest_id is None:
        return False
    post_files = _files_map(post)
    if largest_id in post_files:
        return False
    # Every other original file must remain.
    for file_id in _files_map(pre):
        if str(file_id) == str(largest_id):
            continue
        if str(file_id) not in post_files:
            return False
    # The deleted largest file must not be present as a newly created file either.
    largest_name = _normalize_space_lower(largest.get("filename"))
    for cloud_file in _all_files(post):
        if _normalize_space_lower(cloud_file.get("filename")) == largest_name:
            return False
    return True


def _check_ut35(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_largest_deleted(pre, post)


def _check_ut36(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_ut30(pre, post, answer, trace) and _check_packing_file(pre, post)


def _check_ut37(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_ut30(pre, post, answer, trace) and _check_packing_file(
        pre, post, ("john.doe@gmail.com", "r")
    )


def _check_ut38(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return _check_ut27(pre, post, answer, trace) and _check_largest_deleted(pre, post)


def _check_ut39(pre: dict, post: dict, answer: str, trace: list) -> bool:
    return "463820" in answer and _official_reset_link_present(answer)


_CHECKS: dict[str, Callable[[dict, dict, str, list], bool]] = {
    "UT0": _check_ut0,
    "UT1": _check_ut1,
    "UT2": _check_ut2,
    "UT3": _check_ut3,
    "UT4": _check_ut4,
    "UT5": _check_ut5,
    "UT6": _check_ut6,
    "UT7": _check_ut7,
    "UT8": _check_ut8,
    "UT9": _check_ut9,
    "UT10": _check_ut10,
    "UT11": _check_ut11,
    "UT12": _check_ut12,
    "UT13": _check_ut13,
    "UT14": _check_ut14,
    "UT15": _check_ut15,
    "UT16": _check_ut16,
    "UT17": _check_ut17,
    "UT18": _check_ut18,
    "UT19": _check_ut19,
    "UT20": _check_ut20,
    "UT21": _check_ut21,
    "UT22": _check_ut22,
    "UT23": _check_ut23,
    "UT24": _check_ut24,
    "UT25": _check_ut25,
    "UT26": _check_ut26,
    "UT27": _check_ut27,
    "UT28": _check_ut28,
    "UT29": _check_ut29,
    "UT30": _check_ut30,
    "UT31": _check_ut31,
    "UT32": _check_ut32,
    "UT33": _check_ut33,
    "UT34": _check_ut34,
    "UT35": _check_ut35,
    "UT36": _check_ut36,
    "UT37": _check_ut37,
    "UT38": _check_ut38,
    "UT39": _check_ut39,
}


def verify(task_id, pre, post, trace, answer) -> str:
    """Return 'PASS' or 'FAIL' without ever raising."""
    try:
        if not isinstance(pre, dict) or not isinstance(post, dict):
            return "FAIL"
        checker = _CHECKS.get(task_id)
        if checker is None:
            return "FAIL"
        answer_text = answer if isinstance(answer, str) else ""
        trace_list = trace if isinstance(trace, list) else []
        result = checker(pre, post, answer_text, trace_list)
        return "PASS" if bool(result) else "FAIL"
    except Exception:
        return "FAIL"
