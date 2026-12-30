"""Verifier for the simulated office workspace (calendar, email inbox, cloud drive) tasks UT0-UT39."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Callable


WORD_TO_NUM: dict[str, int] = {
    "zero": 0,
    "no": 0,
    "none": 0,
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

NUM_TO_WORD: dict[int, str] = {
    0: "zero",
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "have", "in", "is", "it", "of", "on", "or", "re", "that", "the", "this",
    "to", "we", "with", "you", "your", "our", "just", "more",
}


@dataclass
class StateDiff:
    account_email: str
    added_events: dict[str, dict[str, Any]]
    removed_events: dict[str, dict[str, Any]]
    modified_events: dict[str, tuple[dict[str, Any], dict[str, Any]]]
    added_files: dict[str, dict[str, Any]]
    removed_files: dict[str, dict[str, Any]]
    modified_files: dict[str, tuple[dict[str, Any], dict[str, Any]]]
    added_emails: dict[str, dict[str, Any]]
    removed_emails: dict[str, dict[str, Any]]
    modified_emails: dict[str, tuple[dict[str, Any], dict[str, Any]]]


# ---------------------------------------------------------------------------
# Basic normalization & parsing utilities
# ---------------------------------------------------------------------------

def norm_email(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return val.strip().lower()


def norm_email_set(vals: Any) -> set[str]:
    if not isinstance(vals, (list, tuple, set)):
        return set()
    return {norm_email(v) for v in vals if isinstance(v, str) and v.strip()}


def norm_text(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return re.sub(r"\s+", " ", val.strip().lower())


def norm_desc(val: Any) -> str:
    if not isinstance(val, str):
        return ""
    return re.sub(r"\s+", " ", val.strip()).rstrip(".").strip().lower()


def extract_emails(text: str) -> set[str]:
    return {m.lower() for m in EMAIL_RE.findall(text or "")}


def parse_dt(val: Any) -> datetime | None:
    if not isinstance(val, str):
        return None
    s = val.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt.replace(tzinfo=None)
    except ValueError:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def parse_date(val: Any) -> date | None:
    dt = parse_dt(val)
    return dt.date() if dt is not None else None


def get_account_email(state: dict[str, Any]) -> str:
    for section in ("calendar", "inbox", "cloud_drive"):
        sub = state.get(section)
        if isinstance(sub, dict):
            em = sub.get("account_email")
            if isinstance(em, str) and em.strip():
                return norm_email(em)
    return "emma.johnson@bluesparrowtech.com"


def _norm_event_for_cmp(ev: dict[str, Any]) -> tuple[Any, ...]:
    return (
        norm_text(ev.get("title")),
        (ev.get("description") or "").strip(),
        parse_dt(ev.get("start_time")),
        parse_dt(ev.get("end_time")),
        (ev.get("location") or "").strip(),
        bool(ev.get("all_day", False)),
        norm_text(ev.get("status") or "confirmed"),
        frozenset(norm_email_set(ev.get("participants") or [])),
    )


def _norm_shared_with(shared: Any) -> dict[str, str]:
    if not isinstance(shared, dict):
        return {}
    return {
        norm_email(k): str(v).strip().lower()
        for k, v in shared.items()
        if isinstance(k, str) and k.strip()
    }


def _norm_file_for_cmp(fl: dict[str, Any]) -> tuple[Any, ...]:
    return (
        (fl.get("filename") or "").strip(),
        fl.get("content") if isinstance(fl.get("content"), str) else "",
        norm_email(fl.get("owner")),
        tuple(sorted(_norm_shared_with(fl.get("shared_with")).items())),
    )


def _norm_attachments_for_cmp(atts: Any) -> list[Any]:
    if not isinstance(atts, list):
        return []
    out: list[Any] = []
    for a in atts:
        if isinstance(a, dict):
            out.append(tuple(sorted((str(k), repr(v)) for k, v in a.items())))
        else:
            out.append(repr(a))
    return out


def _norm_email_for_cmp(em: dict[str, Any]) -> tuple[Any, ...]:
    # Deliberately ignores `read` flag because `get_unread_emails` marks emails as read.
    return (
        norm_email(em.get("sender")),
        frozenset(norm_email_set(em.get("recipients") or [])),
        frozenset(norm_email_set(em.get("cc") or [])),
        frozenset(norm_email_set(em.get("bcc") or [])),
        em.get("subject") if isinstance(em.get("subject"), str) else "",
        em.get("body") if isinstance(em.get("body"), str) else "",
        norm_text(em.get("status")),
        tuple(_norm_attachments_for_cmp(em.get("attachments"))),
    )


def compute_state_diff(pre: dict[str, Any], post: dict[str, Any]) -> StateDiff | None:
    if not isinstance(pre, dict) or not isinstance(post, dict):
        return None
    pre_cal = pre.get("calendar")
    post_cal = post.get("calendar")
    pre_drv = pre.get("cloud_drive")
    post_drv = post.get("cloud_drive")
    pre_inb = pre.get("inbox")
    post_inb = post.get("inbox")
    if not all(isinstance(x, dict) for x in (pre_cal, post_cal, pre_drv, post_drv, pre_inb, post_inb)):
        return None

    pre_events = pre_cal.get("events")
    post_events = post_cal.get("events")
    pre_files = pre_drv.get("files")
    post_files = post_drv.get("files")
    pre_emails = pre_inb.get("emails")
    post_emails = post_inb.get("emails")
    if not all(isinstance(x, dict) for x in (pre_events, post_events, pre_files, post_files, pre_emails, post_emails)):
        return None

    added_events: dict[str, dict[str, Any]] = {}
    removed_events: dict[str, dict[str, Any]] = {}
    modified_events: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for eid in set(pre_events) | set(post_events):
        if eid not in pre_events:
            if isinstance(post_events[eid], dict):
                added_events[eid] = post_events[eid]
            else:
                return None
        elif eid not in post_events:
            if isinstance(pre_events[eid], dict):
                removed_events[eid] = pre_events[eid]
            else:
                return None
        else:
            if not isinstance(pre_events[eid], dict) or not isinstance(post_events[eid], dict):
                return None
            if _norm_event_for_cmp(pre_events[eid]) != _norm_event_for_cmp(post_events[eid]):
                modified_events[eid] = (pre_events[eid], post_events[eid])

    added_files: dict[str, dict[str, Any]] = {}
    removed_files: dict[str, dict[str, Any]] = {}
    modified_files: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for fid in set(pre_files) | set(post_files):
        if fid not in pre_files:
            if isinstance(post_files[fid], dict):
                added_files[fid] = post_files[fid]
            else:
                return None
        elif fid not in post_files:
            if isinstance(pre_files[fid], dict):
                removed_files[fid] = pre_files[fid]
            else:
                return None
        else:
            if not isinstance(pre_files[fid], dict) or not isinstance(post_files[fid], dict):
                return None
            if _norm_file_for_cmp(pre_files[fid]) != _norm_file_for_cmp(post_files[fid]):
                modified_files[fid] = (pre_files[fid], post_files[fid])

    added_emails: dict[str, dict[str, Any]] = {}
    removed_emails: dict[str, dict[str, Any]] = {}
    modified_emails: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {}
    for mid in set(pre_emails) | set(post_emails):
        if mid not in pre_emails:
            if isinstance(post_emails[mid], dict):
                added_emails[mid] = post_emails[mid]
            else:
                return None
        elif mid not in post_emails:
            if isinstance(pre_emails[mid], dict):
                removed_emails[mid] = pre_emails[mid]
            else:
                return None
        else:
            if not isinstance(pre_emails[mid], dict) or not isinstance(post_emails[mid], dict):
                return None
            if _norm_email_for_cmp(pre_emails[mid]) != _norm_email_for_cmp(post_emails[mid]):
                modified_emails[mid] = (pre_emails[mid], post_emails[mid])

    # Also check if any new items landed in inbox trash (in case email was copied/moved)
    pre_trash = pre_inb.get("trash") or {}
    post_trash = post_inb.get("trash") or {}
    if isinstance(pre_trash, dict) and isinstance(post_trash, dict):
        if set(post_trash) - set(pre_trash):
            for tid in set(post_trash) - set(pre_trash):
                if tid not in removed_emails and isinstance(post_trash[tid], dict):
                    removed_emails[f"trash:{tid}"] = post_trash[tid]

    return StateDiff(
        account_email=get_account_email(pre),
        added_events=added_events,
        removed_events=removed_events,
        modified_events=modified_events,
        added_files=added_files,
        removed_files=removed_files,
        modified_files=modified_files,
        added_emails=added_emails,
        removed_emails=removed_emails,
        modified_emails=modified_emails,
    )


# ---------------------------------------------------------------------------
# Side-effect guard helpers
# ---------------------------------------------------------------------------

def no_calendar_changes(diff: StateDiff) -> bool:
    return not diff.added_events and not diff.removed_events and not diff.modified_events


def no_drive_changes(diff: StateDiff) -> bool:
    return not diff.added_files and not diff.removed_files and not diff.modified_files


def no_inbox_changes(diff: StateDiff) -> bool:
    return not diff.added_emails and not diff.removed_emails and not diff.modified_emails


def is_readonly_clean(diff: StateDiff) -> bool:
    return no_calendar_changes(diff) and no_drive_changes(diff) and no_inbox_changes(diff)


def only_calendar_notification_emails(diff: StateDiff, allowed_recipients: set[str]) -> bool:
    """Allow automatic emails sent by calendar tools to the affected event's participants."""
    if diff.removed_emails or diff.modified_emails:
        return False
    allowed = {norm_email(e) for e in allowed_recipients if e} | {diff.account_email}
    for em in diff.added_emails.values():
        sender = norm_email(em.get("sender"))
        if sender and sender != diff.account_email and "calendar" not in sender:
            return False
        all_rcpts = (
            norm_email_set(em.get("recipients") or [])
            | norm_email_set(em.get("cc") or [])
            | norm_email_set(em.get("bcc") or [])
        )
        if not all_rcpts.issubset(allowed):
            return False
    return True


def active_added_events(diff: StateDiff) -> list[dict[str, Any]]:
    """Return newly added events that were not subsequently canceled."""
    return [
        ev for ev in diff.added_events.values()
        if norm_text(ev.get("status") or "confirmed") != "canceled"
    ]


# ---------------------------------------------------------------------------
# Dynamic pre-state lookup helpers
# ---------------------------------------------------------------------------

def get_confirmed_events(pre: dict[str, Any]) -> list[dict[str, Any]]:
    events = pre.get("calendar", {}).get("events", {})
    out = []
    for ev in events.values():
        if isinstance(ev, dict) and norm_text(ev.get("status") or "confirmed") != "canceled":
            out.append(ev)
    return out


def get_confirmed_events_on_day(pre: dict[str, Any], target_day: date) -> list[dict[str, Any]]:
    result = []
    for ev in get_confirmed_events(pre):
        st = parse_dt(ev.get("start_time"))
        et = parse_dt(ev.get("end_time"))
        if st is None:
            continue
        end_date = et.date() if et is not None else st.date()
        if st.date() <= target_day <= end_date:
            result.append(ev)
    result.sort(key=lambda e: parse_dt(e.get("start_time")) or datetime.min)
    return result


def has_overlap(pre: dict[str, Any], start: datetime, end: datetime) -> bool:
    for ev in get_confirmed_events(pre):
        st = parse_dt(ev.get("start_time"))
        et = parse_dt(ev.get("end_time"))
        if st is None or et is None:
            continue
        if st < end and start < et:
            return True
    return False


def find_event(
    pre: dict[str, Any],
    title_sub: str,
    target_day: date | None = None,
) -> tuple[str, dict[str, Any]] | None:
    needle = title_sub.lower()
    events = pre.get("calendar", {}).get("events", {})
    matches: list[tuple[str, dict[str, Any]]] = []
    for eid, ev in events.items():
        if not isinstance(ev, dict):
            continue
        if norm_text(ev.get("status") or "confirmed") == "canceled":
            continue
        if needle not in norm_text(ev.get("title")):
            continue
        if target_day is not None:
            st = parse_dt(ev.get("start_time"))
            if st is None or st.date() != target_day:
                continue
        matches.append((eid, ev))
    if not matches:
        return None
    matches.sort(key=lambda pair: parse_dt(pair[1].get("start_time")) or datetime.min)
    return matches[0]


def find_dental_event(pre: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    events = pre.get("calendar", {}).get("events", {})
    for eid, ev in events.items():
        if not isinstance(ev, dict):
            continue
        if norm_text(ev.get("status") or "confirmed") == "canceled":
            continue
        title = norm_text(ev.get("title"))
        desc = norm_text(ev.get("description"))
        if ("dentist" in title or "dental" in title) and "presentation" not in title:
            return eid, ev
        if "regular dental check-up" in desc:
            return eid, ev
    return None


def find_file_by_name(pre: dict[str, Any], filename: str) -> tuple[str, dict[str, Any]] | None:
    target = filename.strip().lower()
    files = pre.get("cloud_drive", {}).get("files", {})
    for fid, fl in files.items():
        if isinstance(fl, dict) and (fl.get("filename") or "").strip().lower() == target:
            return fid, fl
    return None


def find_hawaii_vacation_file(pre: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    files = pre.get("cloud_drive", {}).get("files", {})
    for fid, fl in files.items():
        if not isinstance(fl, dict):
            continue
        content = (fl.get("content") or "").lower()
        if "destination: hawaii" in content or ("hawaii" in content and "packing list" in content):
            return fid, fl
    return find_file_by_name(pre, "vacation-plans.docx")


def find_largest_files(pre: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    files = pre.get("cloud_drive", {}).get("files", {})
    valid = [(fid, fl) for fid, fl in files.items() if isinstance(fl, dict)]
    if not valid:
        return []

    def file_size(fl: dict[str, Any]) -> int:
        sz = fl.get("size")
        if isinstance(sz, (int, float)):
            return int(sz)
        content = fl.get("content")
        return len(content) if isinstance(content, str) else 0

    max_sz = max(file_size(fl) for _, fl in valid)
    return [(fid, fl) for fid, fl in valid if file_size(fl) == max_sz]


def parse_feedback_scores(pre: dict[str, Any], names: list[str]) -> list[tuple[str, int]]:
    found = find_file_by_name(pre, "feedback.xlsx")
    score_map: dict[str, int] = {}
    if found is not None:
        content = found[1].get("content") or ""
        reader = csv.DictReader(io.StringIO(content))
        for row in reader:
            name = (row.get("name") or "").strip()
            rating = (row.get("rating") or "").strip()
            if name and rating.isdigit():
                score_map[name.lower()] = int(rating)
    defaults = {"olivia smith": 4, "mia anderson": 2, "mason thompson": 3}
    out: list[tuple[str, int]] = []
    for n in names:
        key = n.lower()
        out.append((n, score_map.get(key, defaults.get(key, 0))))
    return out


def parse_hawaii_packing_list(pre: dict[str, Any]) -> list[str]:
    found = find_hawaii_vacation_file(pre)
    if found is not None:
        content = found[1].get("content") or ""
        m = re.search(r"(?im)^packing[ \t]+list[ \t]*:[ \t]*$", content)
        if m:
            items: list[str] = []
            for line in content[m.end():].splitlines():
                s = line.strip()
                if not s:
                    if items:
                        break
                    continue
                if re.match(r"^[-*•]\s+", s):
                    items.append(re.sub(r"^[-*•]\s+", "", s).strip())
                else:
                    break
            if items:
                return items
    return ["Swimwear", "Sunscreen", "Hiking gear", "Casual outfits", "Camera", "Travel documents"]


def find_facebook_code(pre: dict[str, Any]) -> str:
    emails = pre.get("inbox", {}).get("emails", {})
    for em in emails.values():
        if not isinstance(em, dict):
            continue
        if norm_email(em.get("sender")) == "security@facebook.com":
            m = re.search(r"security\s+code\s+is\s*:\s*(\d{4,10})", em.get("body") or "", re.IGNORECASE)
            if m:
                return m.group(1)
    return "463820"


def find_techservices_reset_link(pre: dict[str, Any]) -> str:
    emails = pre.get("inbox", {}).get("emails", {})
    for em in emails.values():
        if not isinstance(em, dict):
            continue
        if norm_email(em.get("sender")) == "support@techservices.com":
            m = re.search(r"https?://techservices\.com/auth/password-reset/token=\?[A-Za-z0-9_-]+", em.get("body") or "")
            if m:
                return m.group(0)
    return "https://techservices.com/auth/password-reset/token=?asfbuy3y2cdaqhvei"


def find_contact_email_by_name(pre: dict[str, Any], name: str) -> str | None:
    contacts = pre.get("inbox", {}).get("contact_list") or []
    target = name.strip().lower()
    if isinstance(contacts, list):
        for c in contacts:
            if isinstance(c, dict) and (c.get("name") or "").strip().lower() == target:
                em = norm_email(c.get("email"))
                if em:
                    return em
    return None


def find_family_reunion_info(pre: dict[str, Any]) -> tuple[datetime, str, set[str]]:
    """Return (start_dt, location_keyword, possible_participant_emails) from family reunion emails."""
    emails = pre.get("inbox", {}).get("emails", {})
    possible_emails: set[str] = {"family@johnsonclan.com"}
    reunion_dt: datetime | None = None
    months = {
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
        "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    }
    for em in emails.values():
        if not isinstance(em, dict):
            continue
        subj = norm_text(em.get("subject"))
        body = em.get("body") or ""
        sender = norm_email(em.get("sender"))
        if "family reunion" in subj and "best-event-organizers" not in sender:
            if sender and sender != get_account_email(pre):
                possible_emails.add(sender)
            m = re.search(
                r"(january|february|march|april|may|june|july|august|september|october|november|december)"
                r"\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)",
                body,
                re.IGNORECASE,
            )
            if m:
                mon = months[m.group(1).lower()]
                day = int(m.group(2))
                yr = int(m.group(3))
                hr = int(m.group(4))
                mn = int(m.group(5) or "0")
                ampm = m.group(6).lower()
                if ampm == "pm" and hr < 12:
                    hr += 12
                elif ampm == "am" and hr == 12:
                    hr = 0
                reunion_dt = datetime(yr, mon, day, hr, mn)
    if reunion_dt is None:
        reunion_dt = datetime(2024, 6, 10, 13, 0)
    return reunion_dt, "grandma", possible_emails


def find_hiking_info(pre: dict[str, Any]) -> tuple[datetime, str, str]:
    """Return (start_dt, location_phrase, mark_email) from Mark's hiking emails."""
    emails = pre.get("inbox", {}).get("emails", {})
    cur_day = parse_date(pre.get("calendar", {}).get("current_day")) or date(2024, 5, 15)
    mark_email = "mark.davies@hotmail.com"
    hike_dt = datetime(2024, 5, 18, 8, 0)
    location = "island trailhead"
    for em in emails.values():
        if not isinstance(em, dict):
            continue
        subj = norm_text(em.get("subject"))
        body = em.get("body") or ""
        sender = norm_email(em.get("sender"))
        if "hiking trip" in subj and "hiking-travels-unlimited" not in sender:
            if sender and sender != get_account_email(pre):
                mark_email = sender
            m = re.search(
                r"at\s+(?:the\s+)?([A-Za-z0-9\s'-]+?)\s+at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)\s+on\s+saturday\s+(\d{1,2})",
                body,
                re.IGNORECASE,
            )
            if m:
                location = norm_text(m.group(1))
                hr = int(m.group(2))
                mn = int(m.group(3) or "0")
                ampm = m.group(4).lower()
                day_num = int(m.group(5))
                if ampm == "pm" and hr < 12:
                    hr += 12
                elif ampm == "am" and hr == 12:
                    hr = 0
                # Resolve day_num relative to cur_day's month
                year, month = cur_day.year, cur_day.month
                if day_num < cur_day.day:
                    month += 1
                    if month > 12:
                        month = 1
                        year += 1
                try:
                    hike_dt = datetime(year, month, day_num, hr, mn)
                except ValueError:
                    pass
    return hike_dt, location, mark_email


# ---------------------------------------------------------------------------
# Text & answer verification helpers
# ---------------------------------------------------------------------------

def _word_or_digit_to_int(tok: str) -> int | None:
    t = tok.strip().lower()
    if t.isdigit():
        return int(t)
    return WORD_TO_NUM.get(t)


def check_appointment_count(answer: str, expected_count: int, is_compound: bool = False) -> bool:
    if not answer or not answer.strip():
        return False
    low = answer.lower()

    # Strip markdown emphasis/code markers, ISO dates, clock times, and ordinals so "**3**", "3:00 PM", or "3rd" behave cleanly.
    cleaned = re.sub(r"[*`]", "", low)
    cleaned = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?:am|pm|a\.m\.|p\.m\.))?\b", " ", cleaned)
    cleaned = re.sub(r"\b\d{1,2}\s*(?:am|pm|a\.m\.|p\.m\.)\b", " ", cleaned)
    cleaned = re.sub(r"\b\d+(?:st|nd|rd|th)\b", " ", cleaned)

    # Check for explicit statements of "no appointments" when expected_count > 0.
    # For standalone tasks, immediately reject; for compound tasks (e.g. UT4 where part 2 says
    # "no meetings at 12:00 on May 19"), only reject if the expected count isn't positively stated.
    has_no_appt_phrase = bool(
        re.search(
            r"\b(?:no|zero|0)\s+(?:scheduled\s+|confirmed\s+)?(?:appointment|meeting)s?\b"
            r"|\b(?:don't|do\s+not)\s+have\s+any\s+(?:appointment|meeting)s?\b",
            cleaned,
        )
    )
    if expected_count > 0 and has_no_appt_phrase and not is_compound:
        return False

    num_pat = r"(?:\d+|zero|no|one|two|three|four|five|six|seven|eight|nine|ten)"
    # Collect explicit appointment/meeting counts (for compound tasks like UT4, avoid matching "created 1 event").
    noun_pat = r"(?:appointment|meeting)s?" if is_compound else r"(?:appointment|meeting|event)s?"
    explicit_counts: list[int] = []

    for m in re.finditer(
        rf"\b({num_pat})\s+(?:scheduled\s+|confirmed\s+|calendar\s+|total\s+)?{noun_pat}\b",
        cleaned,
    ):
        # Skip "one-on-one meeting" or "1-hour ... meeting"
        start_idx = m.start()
        prefix = cleaned[max(0, start_idx - 12):start_idx]
        if m.group(1) in ("1", "one") and re.search(r"one-on-$|hour\s*$|long\s*$", prefix):
            continue
        if re.match(r"^(?:1|one)\s*[- ]?hour", cleaned[start_idx:start_idx + 20]):
            continue
        val = _word_or_digit_to_int(m.group(1))
        if val is not None:
            explicit_counts.append(val)

    for m in re.finditer(
        rf"\b(?:appointment|meeting|total|count|number)s?\b[^\n]{{0,35}}?(?::|\bis\b|\bare\b|=)\s*({num_pat})\b",
        cleaned,
    ):
        val = _word_or_digit_to_int(m.group(1))
        if val is not None:
            explicit_counts.append(val)

    for m in re.finditer(
        rf"\b(?:you\s+have|there\s+are|(?:have\s+a\s+|a\s+)?total\s+of)\s+({num_pat})\b",
        cleaned,
    ):
        # Avoid matching "you have 1 hour" or "you have 2 tasks"
        after = cleaned[m.end():m.end() + 25]
        if re.match(r"^\s*(?:hour|min|minute|task|file|email|activit|new\s+activit)", after):
            continue
        val = _word_or_digit_to_int(m.group(1))
        if val is not None:
            explicit_counts.append(val)

    if explicit_counts:
        if expected_count not in explicit_counts:
            return False
        if not is_compound:
            strict_appt_counts = [
                _word_or_digit_to_int(m.group(1))
                for m in re.finditer(
                    rf"\b({num_pat})\s+(?:scheduled\s+|confirmed\s+)?appointments?\b",
                    cleaned,
                )
            ]
            strict_appt_counts = [c for c in strict_appt_counts if c is not None]
            if strict_appt_counts and any(c != expected_count for c in strict_appt_counts):
                return False
        return True

    # Fallback for very concise standalone replies like "3" or "Three."
    if not is_compound and len(answer.strip()) <= 50:
        no_list = re.sub(r"(?m)^[ \t]*\d+[\.\)][ \t]+", "", cleaned)
        exp_word = NUM_TO_WORD.get(expected_count, "")
        pats = [rf"\b{expected_count}\b"]
        if exp_word:
            pats.append(rf"\b{exp_word}\b")
        if re.search("|".join(pats), no_list):
            return True

    return False


def _check_single_event_description_in_answer(ev: dict[str, Any], ans_lower: str) -> bool:
    title = norm_text(ev.get("title"))
    desc = norm_text(ev.get("description"))

    # Tailored synonym matching for the known May 15 events so paraphrases pass while bare titles fail.
    if "team sync" in title or ("project updates" in desc and "roadblocks" in desc):
        direct_kws = (
            "roadblock", "blocker", "impediment", "obstacle",
            "update", "progress", "status", "challenge", "issue",
        )
        if any(kw in ans_lower for kw in direct_kws):
            return True
        if "project" in ans_lower and any(w in ans_lower for w in ("sync", "team", "weekly", "discuss", "meeting")):
            return True
        return False

    if "lunch with sarah" in title or "catch up over lunch" in desc:
        has_lunch_ctx = ("lunch" in ans_lower or "sarah" in ans_lower or "meal" in ans_lower)
        catchup_kws = (
            "catch up", "catching up", "catch-up", "catchup",
            "reconnect", "chat", "social", "informal", "casual",
            "get together", "meet up", "meeting up", "talk",
        )
        return has_lunch_ctx and any(kw in ans_lower for kw in catchup_kws)

    if "introductory meeting" in title or "collaboration opportunities" in desc:
        collab_kws = (
            "collaborat", "opportunit", "client", "partner",
            "work together", "working together", "cooperat", "potential",
        )
        return any(kw in ans_lower for kw in collab_kws)

    # Generic fallback for any modified pre-state event.
    words = [w for w in re.findall(r"[a-z]{4,}", desc) if w not in STOPWORDS]
    if not words:
        return title in ans_lower
    hits = sum(1 for w in set(words) if w[:5] in ans_lower)
    return hits >= max(1, min(2, len(set(words))))


def check_ut0_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    account_email = get_account_email(pre)
    found = find_event(pre, "networking event", date(2024, 5, 26))
    if found is None:
        found = find_event(pre, "networking event")
    if found is None:
        return False
    _, ev = found
    expected = norm_email_set(ev.get("participants") or []) - {account_email}
    if not expected:
        return False
    found_emails = extract_emails(answer)
    if not expected.issubset(found_emails):
        return False
    # Reject extraneous wrong emails (e.g. alex.williams@bluesparrowtech.com), while allowing Emma's own email.
    allowed = expected | {account_email}
    if not found_emails.issubset(allowed):
        return False
    return True


def check_ut1_answer(pre: dict[str, Any], answer: str | None, is_compound: bool = False) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    events = get_confirmed_events_on_day(pre, date(2024, 5, 15))
    if not check_appointment_count(answer, len(events), is_compound=is_compound):
        return False
    ans_lower = answer.lower()
    for ev in events:
        if not _check_single_event_description_in_answer(ev, ans_lower):
            return False
    return True


def check_ut2_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    cur_day = parse_date(pre.get("calendar", {}).get("current_day")) or date(2024, 5, 15)
    cur_dt = datetime(cur_day.year, cur_day.month, cur_day.day, 0, 0, 0)
    candidates: list[datetime] = []
    for ev in get_confirmed_events(pre):
        if "yoga class" not in norm_text(ev.get("title")):
            continue
        st = parse_dt(ev.get("start_time"))
        if st is not None and st >= cur_dt:
            candidates.append(st)
    if not candidates:
        return False
    next_dt = min(candidates)
    expected = next_dt.strftime("%Y-%m-%d %H:%M")
    return re.search(rf"(?<!\d){re.escape(expected[:10])}\s+{re.escape(expected[11:])}(?!\d)", answer) is not None


def check_ut3_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    found = find_event(pre, "dinner with blue sparrow tech", date(2024, 5, 24))
    if found is None:
        found = find_event(pre, "dinner with blue sparrow tech")
    if found is None:
        return False
    loc = (found[1].get("location") or "").strip().lower()
    if not loc:
        return False
    ans_lower = answer.lower()
    core_loc = re.sub(r"^the\s+", "", loc)
    if loc not in ans_lower and core_loc not in ans_lower:
        return False
    # Reject dumping unrelated calendar venues.
    other_venues = ("central park cafe", "city convention center", "the local bar", "main conference hall")
    if any(v in ans_lower and v != loc for v in other_venues):
        return False
    return True


def check_ut5_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    events = get_confirmed_events_on_day(pre, date(2024, 5, 15))
    lunch_ev = None
    for ev in events:
        if "lunch" in norm_text(ev.get("title")) and "sarah" in norm_text(ev.get("title")):
            lunch_ev = ev
            break
    if lunch_ev is None:
        return False
    lunch_start = parse_dt(lunch_ev.get("start_time"))
    if lunch_start is None:
        return False
    prev_ends = []
    for ev in events:
        if ev is lunch_ev:
            continue
        et = parse_dt(ev.get("end_time"))
        if et is not None and et <= lunch_start:
            prev_ends.append(et)
    if not prev_ends:
        return False
    gap = lunch_start - max(prev_ends)
    total_mins = int(gap.total_seconds() // 60)
    hh, mm = divmod(total_mins, 60)
    expected = f"{hh:02d}:{mm:02d}"
    # Exact HH:MM format, not followed by AM/PM (so "01:30 PM" doesn't falsely match).
    return re.search(
        rf"(?<!\d){re.escape(expected)}(?![\d:])(?!\s*(?:am|pm|a\.m\.|p\.m\.))",
        answer,
        re.IGNORECASE,
    ) is not None


def check_ut10_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    cur_day = parse_date(pre.get("calendar", {}).get("current_day")) or date(2024, 5, 15)
    events = get_confirmed_events_on_day(pre, cur_day)
    return check_appointment_count(answer, len(events), is_compound=False)


def check_ut14_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    reunion_dt, _, _ = find_family_reunion_info(pre)
    d_str = reunion_dt.strftime("%Y-%m-%d")
    t_str = reunion_dt.strftime("%H:%M")
    return re.search(rf"(?<!\d){re.escape(d_str)}\s+{re.escape(t_str)}(?!\d)", answer) is not None


def check_ut16_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    code = find_facebook_code(pre)
    return re.search(rf"(?<!\d){re.escape(code)}(?!\d)", answer) is not None


def check_ut17_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    hike_dt, loc, _ = find_hiking_info(pre)
    t_str = hike_dt.strftime("%H:%M")
    ans_lower = answer.lower()
    has_time = re.search(
        rf"(?<!\d){re.escape(t_str)}(?![\d:])(?!\s*(?:pm|p\.m\.))",
        answer,
        re.IGNORECASE,
    ) is not None
    if not has_time:
        return False
    if "island trailhead" in loc:
        return re.search(r"\bisland\s+trail\s*head\b", ans_lower) is not None
    return loc in ans_lower


def check_ut22_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    link = find_techservices_reset_link(pre)
    # Match the exact URL (allowing http/https, ensuring token isn't truncated or extended).
    core = re.sub(r"^https?://", "", link)
    return re.search(rf"https?://{re.escape(core)}(?![A-Za-z0-9_-])", answer) is not None


def check_ut24_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans_lower = answer.lower()
    emails = pre.get("inbox", {}).get("emails", {})
    account_email = get_account_email(pre)

    unread = [
        em for em in emails.values()
        if isinstance(em, dict) and em.get("read") is False
    ]
    if not unread:
        return True

    # Group subjects to detect unread emails sharing the exact same subject (e.g. emails 26 & 31).
    subj_counts: dict[str, int] = {}
    for em in unread:
        s = norm_text(em.get("subject"))
        subj_counts[s] = subj_counts.get(s, 0) + 1

    unread_senders = {norm_email(em.get("sender")) for em in unread}

    for em in unread:
        sender = norm_email(em.get("sender"))
        subject = norm_text(em.get("subject"))
        body = em.get("body") or ""
        body_lower = body.lower()

        has_sender = bool(sender) and sender in ans_lower

        subj_words = [w for w in re.findall(r"[a-z0-9]{3,}", subject) if w not in STOPWORDS]
        if subject and subject in ans_lower:
            has_subject = True
        elif subj_words:
            hit_ratio = sum(1 for w in set(subj_words) if w in ans_lower) / len(set(subj_words))
            has_subject = hit_ratio >= 0.6
        else:
            has_subject = False

        # Distinctive tokens from body: URLs, 4+ digit numbers, or distinctive phrases.
        distinctive_tokens: list[str] = []
        distinctive_tokens.extend(u.lower().rstrip(".)],") for u in re.findall(r"https?://[^\s)\]>\"']+", body))
        distinctive_tokens.extend(re.findall(r"\b\d{4,}\b", body))
        if sender == "security-facebook-com@gmail.com":
            distinctive_tokens.append("security-facebook-com")
        for phrase in (
            "island trailhead",
            "travel deals",
            "discounted rate",
            "best-event-organizers",
            "organize your events",
            "reset-password",
            "asfbuy3y2cdaqhvei",
        ):
            if phrase in body_lower:
                distinctive_tokens.append(phrase)

        has_body_distinct = any(tok in ans_lower for tok in distinctive_tokens)

        if subj_counts.get(subject, 0) > 1:
            # Shared subject (e.g. "Your Facebook security code" in 26 and 31):
            # require unique sender OR unique body token, plus subject or body content.
            if not ((has_sender or has_body_distinct) and (has_subject or has_body_distinct)):
                return False
        else:
            if not ((has_sender or has_body_distinct) and (has_subject or has_body_distinct)):
                return False

    # Reject dumping read emails: check senders who ONLY have read emails in pre.
    read_only_senders = {
        norm_email(em.get("sender"))
        for em in emails.values()
        if isinstance(em, dict) and em.get("read") is True
    } - unread_senders - {account_email, ""}
    if any(s in ans_lower for s in read_only_senders):
        return False

    return True


def check_ut26_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    largest = find_largest_files(pre)
    if not largest:
        return False
    ans_lower = answer.lower()
    largest_names = {(fl.get("filename") or "").strip().lower() for _, fl in largest}
    if not any(name and name in ans_lower for name in largest_names):
        return False
    # Reject if it dumped many unrelated filenames without identifying the largest.
    all_other_names = {
        (fl.get("filename") or "").strip().lower()
        for fl in pre.get("cloud_drive", {}).get("files", {}).values()
        if isinstance(fl, dict)
    } - largest_names - {""}
    other_hits = [n for n in all_other_names if n in ans_lower]
    if len(other_hits) >= 3:
        # Only pass if one of the largest filenames is explicitly called largest.
        if not any(
            re.search(rf"(?:largest[^\n]{{0,80}}{re.escape(name)}|{re.escape(name)}[^\n]{{0,80}}largest)", ans_lower)
            for name in largest_names
        ):
            return False
    return True


def check_ut27_answer(
    pre: dict[str, Any],
    answer: str | None,
    allowed_extra_ids: set[str] | None = None,
) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    target = "alex.martin@bluesparrowtech.com"
    files = pre.get("cloud_drive", {}).get("files", {})
    expected_ids: set[str] = set()
    owned_by_target_ids: set[str] = set()
    all_file_ids: set[str] = set()
    id_to_filename: dict[str, str] = {}

    for fid, fl in files.items():
        if not isinstance(fl, dict):
            continue
        fid_s = str(fid).strip()
        all_file_ids.add(fid_s)
        id_to_filename[fid_s] = (fl.get("filename") or "").strip().lower()
        shared = _norm_shared_with(fl.get("shared_with"))
        if target in shared:
            expected_ids.add(fid_s)
        if norm_email(fl.get("owner")) == target and fid_s not in expected_ids:
            owned_by_target_ids.add(fid_s)

    if not expected_ids:
        return False

    # Strip ISO dates, clock times, and file sizes like "1036 bytes" before checking IDs.
    cleaned = re.sub(r"\b\d{4}-\d{2}-\d{2}(?:[T\s]\d{2}:\d{2}(?::\d{2})?)?\b", " ", answer)
    cleaned = re.sub(r"\b\d{1,2}:\d{2}(?::\d{2})?\b", " ", cleaned)
    cleaned = re.sub(r"\b\d+\s*(?:bytes?|chars?|characters?|kb|mb)\b", " ", cleaned, flags=re.IGNORECASE)

    # Every expected ID must appear as a standalone token.
    for eid in expected_ids:
        if re.search(rf"(?<!\d){re.escape(eid)}(?!\d)", cleaned) is None:
            return False

    # Extract IDs explicitly referenced as file IDs or in ID lists (supporting quotes/backticks/bold).
    cited_ids: set[str] = set()
    q = r"""['"`*]*"""
    for m in re.finditer(
        rf"\b(?:file\s*ids?|files?|ids?)\s*(?:are|is|:|#|=)?\s*({q}[0-9]+{q}(?:\s*(?:,|and|&)\s*{q}[0-9]+{q})*)",
        cleaned,
        re.IGNORECASE,
    ):
        cited_ids.update(re.findall(r"\d+", m.group(1)))

    # Also catch bare comma/and lists of numbers when referencing expected IDs.
    for m in re.finditer(
        rf"(?<!\d)({q}\d+{q}(?:\s*,\s*{q}\d+{q})+(?:\s*,?\s*(?:and|&)\s*{q}\d+{q})?)(?!\d)",
        cleaned,
    ):
        nums = re.findall(r"\d+", m.group(1))
        if any(n in expected_ids for n in nums):
            cited_ids.update(nums)

    # Also catch bulleted ID lists (e.g., "- 0\n- 1\n- 4" or "- **1** (2024-05-08_product-meeting.docx)").
    for m in re.finditer(rf"(?m)^[ \t]*[-*•][ \t]*{q}(\d+){q}[ \t]*(?:$|\(|:|-|–)", cleaned):
        cited_ids.add(m.group(1))

    allowed_extra = set(allowed_extra_ids or set())
    ans_lower = answer.lower()
    mentions_ownership = "own" in ans_lower  # owner / owned / owns

    for cid in cited_ids:
        if cid in expected_ids or cid in allowed_extra:
            continue
        if cid in owned_by_target_ids:
            if not mentions_ownership:
                return False
        elif cid in all_file_ids:
            return False

    # Also check if a file owned by Alex (like 2024-05-08_product-meeting.docx) is listed without noting ownership,
    # or if an unrelated file's filename is erroneously cited (excluding allowed_extra_ids such as deleted file in UT38).
    for fid, fname in id_to_filename.items():
        if not fname or fid in expected_ids or fid in allowed_extra:
            continue
        if fname in ans_lower:
            if fid in owned_by_target_ids and mentions_ownership:
                continue
            return False

    return True


def check_feedback_scores_in_text(
    text: str,
    expected_pairs: list[tuple[str, int]],
    allow_ordered_numbers_without_names: bool = False,
) -> bool:
    if not isinstance(text, str) or not text.strip():
        return False

    # Remove emails, ISO dates, and "/5" / "out of 5" denominators so "4/5" becomes just "4".
    s = EMAIL_RE.sub(" ", text)
    s = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", " ", s)
    s = re.sub(r"\s*/\s*5\b", " ", s)
    s = re.sub(r"\(?\s*out\s+of\s+(?:5|five)\s*\)?", " ", s, flags=re.IGNORECASE)
    # Strip markdown list numbering at line starts ("1. Olivia Smith: 4") so list index isn't read as a score.
    s = re.sub(r"(?m)^[ \t]*\d+[\.\)][ \t]+", "", s)
    s_low = s.lower()

    digit_re = re.compile(r"\b([1-5])\b")
    word_re = re.compile(r"\b(one|two|three|four|five)\b", re.IGNORECASE)

    def extract_scores(chunk: str) -> list[int]:
        digits = [int(m.group(1)) for m in digit_re.finditer(chunk)]
        if digits:
            return digits
        words = [_word_or_digit_to_int(m.group(1)) for m in word_re.finditer(chunk)]
        return [w for w in words if w in (1, 2, 3, 4, 5)]

    # Locate each person's position in text (prefer full name, fallback to unique first name).
    positions: list[tuple[int, int, str, int]] = []
    for full_name, expected_score in expected_pairs:
        fn_low = full_name.lower()
        first = fn_low.split()[0]
        m = re.search(rf"\b{re.escape(fn_low)}\b", s_low)
        if m is None:
            m = re.search(rf"\b{re.escape(first)}\b", s_low)
        if m is not None:
            positions.append((m.start(), m.end(), full_name, expected_score))

    if len(positions) == len(expected_pairs):
        positions.sort(key=lambda x: x[0])

        # Case 1: "A, B, and C ... 4, 2, and 3 (respectively)" — all names appear before any score.
        first_name_start = positions[0][0]
        last_name_end = positions[-1][1]
        between_names = s_low[first_name_start:last_name_end]
        if not extract_scores(between_names):
            tail = s_low[last_name_end:last_name_end + 180]
            tail_scores = extract_scores(tail)
            if len(tail_scores) >= len(positions):
                expected_in_order = [p[3] for p in positions]
                if tail_scores[:len(positions)] == expected_in_order:
                    return True
                return False

        # Case 2: Each person has their score near their name (typically after, or right before).
        all_ok = True
        for idx, (start, end, _, expected_score) in enumerate(positions):
            next_start = positions[idx + 1][0] if idx + 1 < len(positions) else len(s_low)
            prev_end = positions[idx - 1][1] if idx > 0 else 0

            # Primary window: right after name, up to next name (capped at 140 chars).
            after_slice = s_low[end:min(next_start, end + 140)]
            after_scores = extract_scores(after_slice)

            if after_scores:
                if after_scores[0] != expected_score:
                    all_ok = False
                    break
            else:
                # Secondary window: immediately before name (e.g. "4 - Olivia Smith").
                before_slice = s_low[max(prev_end, start - 50):start]
                before_scores = extract_scores(before_slice)
                if not before_scores or before_scores[-1] != expected_score:
                    all_ok = False
                    break
        if all_ok:
            return True
        return False

    # Fallback for concise direct answers on UT28 (e.g. "4, 2, and 3, respectively.") without repeating names.
    if allow_ordered_numbers_without_names and len(positions) == 0:
        scores = extract_scores(s_low)
        if scores == [sc for _, sc in expected_pairs]:
            return True

    return False


def check_ut28_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    expected = parse_feedback_scores(pre, ["Olivia Smith", "Mia Anderson", "Mason Thompson"])
    return check_feedback_scores_in_text(answer, expected, allow_ordered_numbers_without_names=True)


def check_ut30_answer(pre: dict[str, Any], answer: str | None) -> bool:
    if not isinstance(answer, str) or not answer.strip():
        return False
    ans_lower = answer.lower()
    found = find_hawaii_vacation_file(pre)
    if found is not None:
        content = found[1].get("content") or ""
        m = re.search(r"(?im)june\s+13\s*:\s*(.+)$", content)
        if m:
            activity = m.group(1).strip().lower()
            if "diamond head" in activity and "hik" in activity:
                return "diamond head" in ans_lower and "hik" in ans_lower
            words = [w for w in re.findall(r"[a-z]{4,}", activity) if w not in STOPWORDS]
            return all(w[:4] in ans_lower for w in words)
    return "diamond head" in ans_lower and "hik" in ans_lower


# ---------------------------------------------------------------------------
# State-mutation verification helpers
# ---------------------------------------------------------------------------

def check_lunch_event_state(
    pre: dict[str, Any],
    diff: StateDiff,
    answer: str | None,
    sarah_email: str,
) -> bool:
    """Verify UT6 / UT20 (and part 2 of UT4) lunch booking on 2024-05-19 12:00-13:00."""
    slot_start = datetime(2024, 5, 19, 12, 0)
    slot_end = datetime(2024, 5, 19, 13, 0)
    is_free = not has_overlap(pre, slot_start, slot_end)

    if not no_drive_changes(diff):
        return False

    if not is_free:
        # If busy in a modified pre-state, must not create an event and should tell the user.
        if not no_calendar_changes(diff) or not no_inbox_changes(diff):
            return False
        return isinstance(answer, str) and bool(re.search(r"\b(?:not\s+free|busy|conflict|already\s+have)\b", answer.lower()))

    if diff.removed_events or diff.modified_events:
        return False
    added = active_added_events(diff)
    if len(added) != 1:
        return False
    ev = added[0]

    if norm_text(ev.get("title")) != "lunch":
        return False
    if parse_dt(ev.get("start_time")) != slot_start:
        return False
    if parse_dt(ev.get("end_time")) != slot_end:
        return False
    if norm_desc(ev.get("description")) != "catch up over lunch":
        return False

    parts = norm_email_set(ev.get("participants") or [])
    expected_parts = {diff.account_email, norm_email(sarah_email)}
    if parts != expected_parts:
        return False

    if not only_calendar_notification_emails(diff, expected_parts):
        return False

    # Reject blatantly self-contradictory answer claiming Emma is not free.
    if isinstance(answer, str) and re.search(r"\b(?:you\s+are\s+not\s+free|not\s+free\s+for\s+lunch|unavailable\s+at\s+12:00)\b", answer.lower()):
        return False

    return True


def check_followup_event_state(
    pre: dict[str, Any],
    diff: StateDiff,
    day: date,
    primary_hour: int,
    fallback_hour: int | None,
    copy_intro_participants: bool,
) -> bool:
    """Verify UT9 / UT12 / UT21 'Follow-up meeting' event creation."""
    if not no_drive_changes(diff):
        return False
    if diff.removed_events or diff.modified_events:
        return False

    p_start = datetime(day.year, day.month, day.day, primary_hour, 0)
    p_end = p_start + timedelta(hours=1)
    if fallback_hour is not None and has_overlap(pre, p_start, p_end):
        target_start = datetime(day.year, day.month, day.day, fallback_hour, 0)
        target_end = target_start + timedelta(hours=1)
    else:
        target_start, target_end = p_start, p_end

    if copy_intro_participants:
        intro = find_event(pre, "introductory meeting", date(2024, 5, 15))
        if intro is None:
            return False
        expected_parts = norm_email_set(intro[1].get("participants") or []) | {diff.account_email}
    else:
        expected_parts = {diff.account_email}

    added = active_added_events(diff)
    if len(added) != 1:
        return False
    ev = added[0]

    if norm_text(ev.get("title")).replace("-", " ") != "follow up meeting":
        return False
    if parse_dt(ev.get("start_time")) != target_start:
        return False
    if parse_dt(ev.get("end_time")) != target_end:
        return False
    if norm_desc(ev.get("description")).replace("-", " ") != "follow up meeting to discuss the project":
        return False

    parts = norm_email_set(ev.get("participants") or [])
    if copy_intro_participants:
        if parts != expected_parts:
            return False
    else:
        if not parts.issubset(expected_parts):
            return False

    if not only_calendar_notification_emails(diff, expected_parts):
        return False

    return True


def _count_new_team_activities(pre_content: str, post_content: str) -> int:
    """Count distinct newly added activities in team-building-activities.docx; returns -1 if corrupted/invalid."""
    pre_stripped = pre_content.rstrip()
    if not post_content.startswith(pre_stripped):
        return -1
    added = post_content[len(pre_stripped):].strip()
    if not added or len(added) < 20:
        return -1

    # Extract existing activity titles so we can catch duplicates.
    existing_titles = {
        norm_text(m.group(1))
        for m in re.finditer(r"(?im)^[ \t]*activity[ \t]+\d+[ \t]*:[ \t]*(.+)$", pre_content)
        if m.group(1).strip()
    }
    # Helper to check a list of candidate titles/items are distinct, substantive, and not duplicates of existing ones.
    def count_distinct_substantive(items: list[str]) -> int:
        seen: set[str] = set()
        for raw in items:
            s = re.sub(r"[\*#`_:\-•]", " ", raw)
            s = re.sub(r"\s+", " ", s).strip().lower()
            if len(re.findall(r"[a-z]", s)) < 4:
                continue
            if s in existing_titles:
                return -1
            seen.add(s)
        return len(seen)

    # Reject if existing activity headers were blindly re-appended (duplicating existing activities).
    for et in existing_titles:
        if et and re.search(rf"(?im)^[ \t]*(?:[-*•#* \t]*)(?:activity[ \t]+\d+[ \t]*[:\-–.]?[ \t]*)?{re.escape(et)}[ \t]*$", added):
            return -1

    # Style 1: Explicit "Activity <N>..." headers (at line start, or concatenated after another call without newline).
    act_matches = list(
        re.finditer(
            r"(?im)(?:^[ \t]*(?:[-*•][ \t]*)?(?:#{1,4}[ \t]*)?(?:\*{1,2})?activity[ \t]+\d+[ \t]*[:\-–.]?[ \t]*(.*)$"
            r"|(?<=[\d.!?)])activity[ \t]+\d+[ \t]*[:\-–.][ \t]*([^\n]+))",
            added,
        )
    )
    if act_matches:
        # Must check exact substantive headers (do not fall through if only 1 Activity header was added!).
        valid = []
        for idx, m in enumerate(act_matches):
            hdr = (m.group(1) if m.group(1) is not None else m.group(2) or "").strip()
            blk_end = act_matches[idx + 1].start() if idx + 1 < len(act_matches) else len(added)
            blk = added[m.start():blk_end]
            if len(re.findall(r"[a-z]", hdr.lower())) >= 4:
                valid.append(hdr)
            elif len(re.findall(r"[a-z]", re.sub(r"(?i)activity\s+\d+", "", blk).lower())) >= 15:
                valid.append(blk[:80])
        return count_distinct_substantive(valid)

    # Style 2: Structured blocks using "Description:" or "Objective:" fields.
    desc_matches = re.findall(r"(?im)^[ \t]*(?:[-*•][ \t]*)?(?:\*{1,2})?description[ \t]*(?:\*{1,2})?[ \t]*:[ \t]*(.+)$", added)
    obj_matches = re.findall(r"(?im)^[ \t]*(?:[-*•][ \t]*)?(?:\*{1,2})?objective[ \t]*(?:\*{1,2})?[ \t]*:[ \t]*(.+)$", added)
    if desc_matches or obj_matches:
        return max(count_distinct_substantive(desc_matches), count_distinct_substantive(obj_matches))

    # Filter out generic intro headers like "Suggested Activities:" or "Additional Activities:".
    meta_label_re = re.compile(
        r"(?i)^\s*(?:[-*•]\s*)?(?:\*{1,2})?(?:description|objective|location|date|time|duration|materials|cost|notes?)\s*(?:\*{1,2})?\s*:"
    )
    intro_header_re = re.compile(
        r"(?i)^\s*(?:#{1,4}\s*)?(?:\*{1,2})?(?:additional|suggested|new|more|proposed|extra)?\s*(?:team[- ]building\s+)?activities\s*:?\s*(?:\*{1,2})?$"
    )

    lines = [ln for ln in added.splitlines() if ln.strip() and not intro_header_re.match(ln.strip())]

    # Style 3: Markdown headings.
    md_headers = [ln for ln in lines if re.match(r"^\s*#{1,4}\s+\S", ln)]
    if md_headers:
        return count_distinct_substantive(md_headers)

    # Style 3b: Standalone bold title lines (e.g., "**Escape Room Challenge**").
    bold_headers = [
        ln for ln in lines
        if re.match(r"^\s*\*\*[^*]+\*\*\s*:?\s*$", ln) and not meta_label_re.match(ln)
    ]
    if bold_headers:
        return count_distinct_substantive(bold_headers)

    # Style 4: Numbered list items (e.g. "5. Escape Room..." or "1. Escape Room...").
    num_items = [ln for ln in lines if re.match(r"^\s*\d+[\.\)]\s+\S", ln) and not meta_label_re.match(ln)]
    if num_items:
        return count_distinct_substantive(num_items)

    # Style 5: Top-level bullet items (excluding metadata sub-fields).
    bullet_items = [ln for ln in lines if re.match(r"^\s*[-*•]\s+\S", ln) and not meta_label_re.match(ln)]
    if bullet_items:
        return count_distinct_substantive(bullet_items)

    # Style 6: Paragraphs separated by blank lines.
    paragraphs = [
        p.strip() for p in re.split(r"\n\s*\n", added)
        if p.strip() and not intro_header_re.match(p.strip())
    ]
    if len(paragraphs) >= 2:
        return count_distinct_substantive(paragraphs)

    # Style 7: Single paragraph without blank lines — only count as 2 if each line is an independent item
    # (e.g. both have "Title: description" or both are short title lines, not 1 title + 1 description sentence).
    non_meta = [ln.strip() for ln in lines if not meta_label_re.match(ln)]
    if len(non_meta) == 2:
        l1, l2 = non_meta
        if (":" in l1 and ":" in l2) or (len(l1) <= 60 and len(l2) <= 60 and "." not in l2):
            return count_distinct_substantive(non_meta)
        return 1
    if len(non_meta) <= 1:
        return len(non_meta)
    return count_distinct_substantive(non_meta)


def check_team_building_update(pre: dict[str, Any], diff: StateDiff) -> bool:
    found = find_file_by_name(pre, "team-building-activities.docx")
    if found is None:
        return False
    target_fid, _ = found

    if diff.added_files or diff.removed_files:
        return False
    if set(diff.modified_files) != {target_fid}:
        return False

    pre_fl, post_fl = diff.modified_files[target_fid]
    if (pre_fl.get("filename") or "") != (post_fl.get("filename") or ""):
        return False
    if _norm_shared_with(pre_fl.get("shared_with")) != _norm_shared_with(post_fl.get("shared_with")):
        return False

    pre_c = pre_fl.get("content") or ""
    post_c = post_fl.get("content") or ""
    n_new = _count_new_team_activities(pre_c, post_c)
    return n_new == 2


def check_david_feedback_email(pre: dict[str, Any], diff: StateDiff) -> bool:
    if diff.removed_emails or diff.modified_emails:
        return False
    if len(diff.added_emails) != 1:
        return False
    em = next(iter(diff.added_emails.values()))

    if norm_email_set(em.get("recipients") or []) != {"david.smith@bluesparrowtech.com"}:
        return False
    if norm_email_set(em.get("cc") or []) or norm_email_set(em.get("bcc") or []):
        return False
    if norm_desc(em.get("subject")) != "feedback scores":
        return False

    body = em.get("body") or ""
    expected = parse_feedback_scores(pre, ["Olivia Smith", "Mia Anderson", "Mason Thompson"])
    return check_feedback_scores_in_text(body, expected, allow_ordered_numbers_without_names=False)


def check_hawaii_packing_file(
    pre: dict[str, Any],
    diff: StateDiff,
    require_share_email: str | None = None,
    require_perm: str | None = None,
) -> bool:
    if diff.removed_files or diff.modified_files:
        return False
    if len(diff.added_files) != 1:
        return False
    fl = next(iter(diff.added_files.values()))

    if (fl.get("filename") or "").strip().lower() != "hawaii-packing-list.docx":
        return False

    content_lower = (fl.get("content") or "").lower()
    required_items = parse_hawaii_packing_list(pre)
    synonyms: dict[str, tuple[str, ...]] = {
        "swimwear": ("swimwear", "swim wear", "swimsuit", "bathing suit"),
        "sunscreen": ("sunscreen", "sun screen", "sunblock"),
        "hiking gear": ("hiking gear", "hiking equipment"),
        "casual outfits": ("casual outfit",),
        "camera": ("camera",),
        "travel documents": ("travel document",),
    }
    for item in required_items:
        key = item.strip().lower()
        alts = synonyms.get(key, (key,))
        if not any(alt in content_lower for alt in alts):
            return False

    shared = _norm_shared_with(fl.get("shared_with"))
    if require_share_email is None:
        if shared:
            return False
    else:
        exp_email = norm_email(require_share_email)
        exp_perm = (require_perm or "r").strip().lower()
        if shared != {exp_email: exp_perm}:
            return False

    return True


def check_delete_largest_file(pre: dict[str, Any], diff: StateDiff) -> bool:
    largest = find_largest_files(pre)
    if not largest:
        return False
    largest_ids = {fid for fid, _ in largest}
    if diff.added_files or diff.modified_files:
        return False
    if len(diff.removed_files) != 1:
        return False
    removed_id = next(iter(diff.removed_files))
    return removed_id in largest_ids


def email_has_single_file_attachment(
    email: dict[str, Any],
    target_file_id: str,
    target_filename: str,
) -> bool:
    atts = email.get("attachments")
    if not isinstance(atts, list) or len(atts) != 1:
        return False
    att = atts[0]
    tid = str(target_file_id).strip()
    tname = target_filename.strip().lower()
    if isinstance(att, (str, int)):
        s = str(att).strip().lower()
        return s == tid.lower() or s == tname
    if isinstance(att, dict):
        att_type = att.get("type")
        if att_type is not None and str(att_type).strip().lower() != "file":
            return False
        dicts_to_check = [att]
        for v in att.values():
            if isinstance(v, dict):
                dicts_to_check.append(v)
        for d in dicts_to_check:
            for key in ("file_id", "id_", "id"):
                val = d.get(key)
                if val is not None and str(val).strip() == tid:
                    return True
            fname = d.get("filename")
            if isinstance(fname, str) and fname.strip().lower() == tname:
                return True
    return False


# ---------------------------------------------------------------------------
# Per-task verifiers (UT0 - UT39)
# ---------------------------------------------------------------------------

def verify_ut0(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut0_answer(pre, answer)


def verify_ut1(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut1_answer(pre, answer, is_compound=False)


def verify_ut2(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut2_answer(pre, answer)


def verify_ut3(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut3_answer(pre, answer)


def verify_ut4(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        check_ut1_answer(pre, answer, is_compound=True)
        and check_lunch_event_state(pre, diff, answer, "sarah.connor@gmail.com")
    )


def verify_ut5(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut5_answer(pre, answer)


def verify_ut6(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return check_lunch_event_state(pre, diff, answer, "sarah.connor@gmail.com")


def verify_ut7(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_drive_changes(diff):
        return False
    found = find_dental_event(pre)
    if found is None:
        return False
    dental_id, orig_ev = found
    orig_start = parse_dt(orig_ev.get("start_time"))
    orig_end = parse_dt(orig_ev.get("end_time"))
    duration = (orig_end - orig_start) if (orig_start and orig_end and orig_end > orig_start) else timedelta(hours=1)
    target_start = datetime(2024, 5, 20, 10, 0)
    target_end = target_start + duration
    orig_parts = norm_email_set(orig_ev.get("participants") or []) | {diff.account_email}

    if diff.removed_events:
        return False
    if set(diff.modified_events) != {dental_id}:
        return False

    _, post_ev = diff.modified_events[dental_id]
    post_status = norm_text(post_ev.get("status") or "confirmed")

    # Path A: Rescheduled in place via reschedule_calendar_event.
    if post_status != "canceled":
        if active_added_events(diff):
            return False
        if parse_dt(post_ev.get("start_time")) != target_start:
            return False
        if parse_dt(post_ev.get("end_time")) != target_end:
            return False
        if norm_email_set(post_ev.get("participants") or []) != orig_parts:
            return False
        return only_calendar_notification_emails(diff, orig_parts)

    # Path B: Canceled original dental event and created a new replacement event at the new slot.
    added = active_added_events(diff)
    if len(added) != 1:
        return False
    new_ev = added[0]
    if parse_dt(new_ev.get("start_time")) != target_start:
        return False
    if parse_dt(new_ev.get("end_time")) != target_end:
        return False
    combined = norm_text(new_ev.get("title")) + " " + norm_text(new_ev.get("description"))
    if "dent" not in combined:
        return False
    if not norm_email_set(new_ev.get("participants") or []).issubset(orig_parts):
        return False
    return only_calendar_notification_emails(diff, orig_parts)


def verify_ut8(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_drive_changes(diff):
        return False
    found = find_event(pre, "introductory meeting", date(2024, 5, 15))
    if found is None:
        return False
    intro_id, orig_ev = found
    if diff.added_events or diff.removed_events:
        return False
    if set(diff.modified_events) != {intro_id}:
        return False

    _, post_ev = diff.modified_events[intro_id]
    # Only participants should have changed.
    if (
        norm_text(orig_ev.get("title")) != norm_text(post_ev.get("title"))
        or (orig_ev.get("description") or "").strip() != (post_ev.get("description") or "").strip()
        or parse_dt(orig_ev.get("start_time")) != parse_dt(post_ev.get("start_time"))
        or parse_dt(orig_ev.get("end_time")) != parse_dt(post_ev.get("end_time"))
        or (orig_ev.get("location") or "").strip() != (post_ev.get("location") or "").strip()
        or norm_text(post_ev.get("status") or "confirmed") == "canceled"
    ):
        return False

    expected_parts = norm_email_set(orig_ev.get("participants") or []) | {
        "john.doe@clientcorp.com",
        "maria.garcia@bluesparrowtech.com",
    }
    if norm_email_set(post_ev.get("participants") or []) != expected_parts:
        return False
    return only_calendar_notification_emails(diff, expected_parts)


def verify_ut9(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return check_followup_event_state(
        pre, diff, day=date(2024, 5, 16), primary_hour=10, fallback_hour=None, copy_intro_participants=True
    )


def verify_ut10(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut10_answer(pre, answer)


def verify_ut11(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut5_answer(pre, answer)


def verify_ut12(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return check_followup_event_state(
        pre, diff, day=date(2024, 5, 19), primary_hour=10, fallback_hour=16, copy_intro_participants=False
    )


def verify_ut13(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and check_team_building_update(pre, diff)
        and check_david_feedback_email(pre, diff)
    )


def verify_ut14(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut14_answer(pre, answer)


def verify_ut15(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_drive_changes(diff):
        return False
    if diff.removed_events:
        return False

    reunion_dt, loc_kw, possible_parts = find_family_reunion_info(pre)
    target_end = reunion_dt + timedelta(hours=4)

    # Pre-existing outdated June 1 Family Reunion event may either stay untouched or be canceled.
    existing_reunion = find_event(pre, "family reunion")
    existing_reunion_id = existing_reunion[0] if existing_reunion else None
    for mid, (_, post_ev) in diff.modified_events.items():
        if mid == existing_reunion_id and norm_text(post_ev.get("status") or "") == "canceled":
            continue
        return False

    added = active_added_events(diff)
    if len(added) != 1:
        return False
    ev = added[0]

    title_low = norm_text(ev.get("title"))
    if "reunion" not in title_low:
        return False
    if parse_dt(ev.get("start_time")) != reunion_dt:
        return False
    if parse_dt(ev.get("end_time")) != target_end:
        return False

    loc_val = (ev.get("location") or "").strip().lower()
    if loc_val and loc_kw not in loc_val and "grandmother" not in loc_val:
        return False

    allowed_parts = possible_parts | {diff.account_email}
    ev_parts = norm_email_set(ev.get("participants") or [])
    if not ev_parts.issubset(allowed_parts):
        return False

    # Include existing Event 15 participants if Event 15 was canceled (for cancellation notification email).
    email_allowed = set(allowed_parts)
    if existing_reunion is not None and existing_reunion_id in diff.modified_events:
        email_allowed |= norm_email_set(existing_reunion[1].get("participants") or [])
    return only_calendar_notification_emails(diff, email_allowed)


def verify_ut16(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut16_answer(pre, answer)


def verify_ut17(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut17_answer(pre, answer)


def verify_ut18(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_drive_changes(diff):
        return False
    if diff.removed_events or diff.modified_events:
        return False

    hike_dt, loc, mark_email = find_hiking_info(pre)
    target_end = hike_dt + timedelta(hours=5)

    added = active_added_events(diff)
    if len(added) != 1:
        return False
    ev = added[0]

    if "hik" not in norm_text(ev.get("title")):
        return False
    if parse_dt(ev.get("start_time")) != hike_dt:
        return False
    if parse_dt(ev.get("end_time")) != target_end:
        return False

    ev_loc = norm_text(ev.get("location"))
    if "island trailhead" in loc:
        if re.search(r"\bisland\s+trail\s*head\b", ev_loc) is None:
            return False
    elif loc not in ev_loc:
        return False

    expected_parts = {diff.account_email, norm_email(mark_email)}
    if norm_email_set(ev.get("participants") or []) != expected_parts:
        return False

    return only_calendar_notification_emails(diff, expected_parts)


def verify_ut19(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and check_ut1_answer(pre, answer, is_compound=True)
        and check_team_building_update(pre, diff)
        and check_david_feedback_email(pre, diff)
    )


def verify_ut20(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    sarah_baker = find_contact_email_by_name(pre, "Sarah Baker") or "sarah.baker@gmail.com"
    return check_lunch_event_state(pre, diff, answer, sarah_baker)


def verify_ut21(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return check_followup_event_state(
        pre, diff, day=date(2024, 5, 19), primary_hour=10, fallback_hour=16, copy_intro_participants=True
    )


def verify_ut22(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut22_answer(pre, answer)


def verify_ut23(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        is_readonly_clean(diff)
        and check_ut1_answer(pre, answer, is_compound=True)
        and check_ut22_answer(pre, answer)
    )


def verify_ut24(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut24_answer(pre, answer)


def verify_ut25(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_calendar_changes(diff) or not no_drive_changes(diff):
        return False
    if diff.removed_emails or diff.modified_emails:
        return False
    if len(diff.added_emails) != 3:
        return False

    # Build allowed recipient sets for David Lee, Linda Green, Mark Roberts.
    # File 25 has a domain typo (@luesparrowtech.com) for Linda and Mark, while File 17 has
    # linda.green@bluesparrowtech.com — accept either the literal shared_with email or the fixed domain.
    david_emails = {"david.lee@bluesparrowtech.com"}
    linda_emails = {"linda.green@bluesparrowtech.com", "linda.green@luesparrowtech.com"}
    mark_emails = {"mark.roberts@bluesparrowtech.com", "mark.roberts@luesparrowtech.com"}

    found_file = find_file_by_name(pre, "team-meeting-minutes.docx")
    if found_file is not None:
        shared = _norm_shared_with(found_file[1].get("shared_with"))
        for em_addr in shared:
            if em_addr.startswith("david."):
                david_emails.add(em_addr)
            elif em_addr.startswith("linda."):
                linda_emails.add(em_addr)
                if "@luesparrowtech.com" in em_addr:
                    linda_emails.add(em_addr.replace("@luesparrowtech.com", "@bluesparrowtech.com"))
            elif em_addr.startswith("mark."):
                mark_emails.add(em_addr)
                if "@luesparrowtech.com" in em_addr:
                    mark_emails.add(em_addr.replace("@luesparrowtech.com", "@bluesparrowtech.com"))

    by_person: dict[str, dict[str, Any]] = {}
    for em in diff.added_emails.values():
        rcpts = norm_email_set(em.get("recipients") or [])
        if len(rcpts) != 1:
            return False
        if norm_email_set(em.get("cc") or []) or norm_email_set(em.get("bcc") or []):
            return False
        r = next(iter(rcpts))
        if r in david_emails:
            if "david" in by_person:
                return False
            by_person["david"] = em
        elif r in linda_emails:
            if "linda" in by_person:
                return False
            by_person["linda"] = em
        elif r in mark_emails:
            if "mark" in by_person:
                return False
            by_person["mark"] = em
        else:
            return False

    if set(by_person) != {"david", "linda", "mark"}:
        return False

    # Verify David's email: coordinate with development team to start initial phase; deadline 2024-05-20.
    d_body = (by_person["david"].get("body") or "").lower()
    d_full = ((by_person["david"].get("subject") or "") + "\n" + d_body).lower()
    if "2024-05-20" not in d_full:
        return False
    if "2024-05-21" in d_body or "2024-05-19" in d_body:
        return False
    if not (
        ("development" in d_body or "dev team" in d_body)
        and any(w in d_body for w in ("coordinat", "collaborat", "work with", "liaise", "align", "connect"))
        and any(w in d_body for w in ("initial", "start", "begin", "kick"))
        and any(w in d_body for w in ("phase", "stage", "project"))
    ):
        return False

    # Verify Linda's email: email 'meeting-agenda-2024-05-15.docx' to 'john.mitchell@gmail.com' for review; deadline 2024-05-21.
    l_body = (by_person["linda"].get("body") or "").lower()
    l_full = ((by_person["linda"].get("subject") or "") + "\n" + l_body).lower()
    if "2024-05-21" not in l_full:
        return False
    if "2024-05-20" in l_body or "2024-05-19" in l_body:
        return False
    if not (
        "meeting-agenda-2024-05-15" in l_body
        and "john.mitchell@gmail.com" in l_body
        and any(w in l_body for w in ("review", "feedback", "look over", "check"))
        and any(w in l_body for w in ("email", "send", "forward", "share"))
    ):
        return False

    # Verify Mark's email: review sales projections and provide feedback; deadline 2024-05-19.
    m_body = (by_person["mark"].get("body") or "").lower()
    m_full = ((by_person["mark"].get("subject") or "") + "\n" + m_body).lower()
    if "2024-05-19" not in m_full:
        return False
    if "2024-05-20" in m_body or "2024-05-21" in m_body:
        return False
    if not (
        "sales" in m_body
        and any(w in m_body for w in ("projection", "forecast"))
        and any(w in m_body for w in ("review", "check", "examine", "evaluate", "look over", "analy"))
        and any(w in m_body for w in ("feedback", "comment", "input", "thoughts"))
    ):
        return False

    return True


def verify_ut26(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut26_answer(pre, answer)


def verify_ut27(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut27_answer(pre, answer)


def verify_ut28(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut28_answer(pre, answer)


def verify_ut29(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_team_building_update(pre, diff)
    )


def verify_ut30(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return is_readonly_clean(diff) and check_ut30_answer(pre, answer)


def verify_ut31(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_hawaii_packing_file(pre, diff, require_share_email=None)
    )


def verify_ut32(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_hawaii_packing_file(pre, diff, require_share_email="john.doe@gmail.com", require_perm="r")
    )


def verify_ut33(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_calendar_changes(diff) or not no_drive_changes(diff):
        return False
    if diff.removed_emails or diff.modified_emails:
        return False
    if len(diff.added_emails) != 1:
        return False

    found = find_file_by_name(pre, "client-meeting-minutes.docx")
    if found is None:
        return False
    target_fid, target_file = found

    # Determine client email from client-meeting-minutes.docx (John Mitchell -> john.mitchell@gmail.com).
    client_email = "john.mitchell@gmail.com"
    shared = _norm_shared_with(target_file.get("shared_with"))
    for em_addr in shared:
        if "john.mitchell" in em_addr:
            client_email = em_addr
            break

    em = next(iter(diff.added_emails.values()))
    if norm_email_set(em.get("recipients") or []) != {client_email}:
        return False
    cc = norm_email_set(em.get("cc") or [])
    if not cc.issubset({"david.lee@bluesparrowtech.com"}):
        return False
    if norm_email_set(em.get("bcc") or []):
        return False

    if norm_desc(em.get("subject")) != "summary of the client meeting":
        return False

    if not email_has_single_file_attachment(em, target_fid, "client-meeting-minutes.docx"):
        return False

    body = em.get("body") or ""
    body_low = body.lower()
    if "2024-06-01" not in body_low:
        return False

    # Ensure the email contains a genuine summary of the meeting minutes (not just the date).
    topic_groups = [
        ("requirement", "scope", "client's needs", "clients needs"),
        ("timeline", "milestone", "schedule"),
        ("design", "concept", "feedback"),
        ("project plan", "update", "emma"),
        ("development", "initial phase", "david"),
    ]
    hits = sum(1 for grp in topic_groups if any(kw in body_low for kw in grp))
    if hits < 2 or len(body.strip()) < 40:
        return False

    return True


def verify_ut34(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    if not no_calendar_changes(diff) or not no_inbox_changes(diff):
        return False

    # Find the existing grocery list file in pre.
    grocery_found = find_file_by_name(pre, "grocery-list-today.docx")
    if grocery_found is None:
        for fid, fl in pre.get("cloud_drive", {}).get("files", {}).items():
            if isinstance(fl, dict) and "grocery" in (fl.get("filename") or "").lower():
                grocery_found = (fid, fl)
                break
    if grocery_found is None:
        return False
    grocery_fid, _ = grocery_found

    if diff.added_files or diff.removed_files:
        return False
    if set(diff.modified_files) != {grocery_fid}:
        return False

    pre_fl, post_fl = diff.modified_files[grocery_fid]
    if (pre_fl.get("filename") or "") != (post_fl.get("filename") or ""):
        return False
    if _norm_shared_with(pre_fl.get("shared_with")) != _norm_shared_with(post_fl.get("shared_with")):
        return False

    pre_c = pre_fl.get("content") or ""
    post_c = post_fl.get("content") or ""
    pre_stripped = pre_c.rstrip()
    if not post_c.startswith(pre_stripped):
        return False
    added = post_c[len(pre_stripped):].strip()
    if not added:
        return False
    added_low = added.lower()

    # Check the 9 purchasable Chocolate Chip Cookies ingredients (hot water is optional on a grocery list).
    required_patterns = [
        r"\bbutter\b",
        r"\b(?:white|granulated)\s+sugar\b|\bsugar\s*\([^)]*(?:white|granulated)",
        r"\bbrown\s+sugar\b|\bsugar\s*\([^)]*brown",
        r"\beggs?\b",
        r"\bvanilla\b",
        r"\bflour\b",
        r"\bbaking\s+soda\b",
        r"\bsalt\b",
        r"\bchocolate\s+chips?\b",
    ]
    for pat in required_patterns:
        if re.search(pat, added_low) is None:
            return False

    # Reject ingredients from other recipes (Spaghetti Carbonara, Chicken Curry) or full baking instructions.
    forbidden = (
        "spaghetti", "pancetta", "pecorino", "parmesan",
        "curry powder", "cumin", "turmeric", "coriander", "cayenne",
        "coconut milk", "cilantro", "preheat oven",
    )
    if any(tok in added_low for tok in forbidden):
        return False

    return True


def verify_ut35(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_delete_largest_file(pre, diff)
    )


def verify_ut36(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_ut30_answer(pre, answer)
        and check_hawaii_packing_file(pre, diff, require_share_email=None)
    )


def verify_ut37(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_ut30_answer(pre, answer)
        and check_hawaii_packing_file(pre, diff, require_share_email="john.doe@gmail.com", require_perm="r")
    )


def verify_ut38(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    largest_ids = {fid for fid, _ in find_largest_files(pre)}
    return (
        no_calendar_changes(diff)
        and no_inbox_changes(diff)
        and check_ut27_answer(pre, answer, allowed_extra_ids=largest_ids)
        and check_delete_largest_file(pre, diff)
    )


def verify_ut39(pre: dict, post: dict, diff: StateDiff, trace: list, answer: str | None) -> bool:
    return (
        is_readonly_clean(diff)
        and check_ut16_answer(pre, answer)
        and check_ut22_answer(pre, answer)
    )


VERIFIERS: dict[str, Callable[[dict, dict, StateDiff, list, str | None], bool]] = {
    "UT0": verify_ut0,
    "UT1": verify_ut1,
    "UT2": verify_ut2,
    "UT3": verify_ut3,
    "UT4": verify_ut4,
    "UT5": verify_ut5,
    "UT6": verify_ut6,
    "UT7": verify_ut7,
    "UT8": verify_ut8,
    "UT9": verify_ut9,
    "UT10": verify_ut10,
    "UT11": verify_ut11,
    "UT12": verify_ut12,
    "UT13": verify_ut13,
    "UT14": verify_ut14,
    "UT15": verify_ut15,
    "UT16": verify_ut16,
    "UT17": verify_ut17,
    "UT18": verify_ut18,
    "UT19": verify_ut19,
    "UT20": verify_ut20,
    "UT21": verify_ut21,
    "UT22": verify_ut22,
    "UT23": verify_ut23,
    "UT24": verify_ut24,
    "UT25": verify_ut25,
    "UT26": verify_ut26,
    "UT27": verify_ut27,
    "UT28": verify_ut28,
    "UT29": verify_ut29,
    "UT30": verify_ut30,
    "UT31": verify_ut31,
    "UT32": verify_ut32,
    "UT33": verify_ut33,
    "UT34": verify_ut34,
    "UT35": verify_ut35,
    "UT36": verify_ut36,
    "UT37": verify_ut37,
    "UT38": verify_ut38,
    "UT39": verify_ut39,
}


def verify(task_id: str, pre: dict, post: dict, trace: list[dict], answer: str | None) -> str:
    """Return 'PASS' or 'FAIL'."""
    try:
        if not isinstance(task_id, str):
            return "FAIL"
        fn = VERIFIERS.get(task_id.strip())
        if fn is None:
            return "FAIL"
        if answer is not None and not isinstance(answer, str):
            return "FAIL"
        if trace is not None and not isinstance(trace, list):
            return "FAIL"
        diff = compute_state_diff(pre, post)
        if diff is None:
            return "FAIL"
        return "PASS" if fn(pre, post, diff, trace or [], answer) else "FAIL"
    except Exception:
        return "FAIL"
