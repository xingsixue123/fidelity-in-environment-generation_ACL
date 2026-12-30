"""Simulated office workspace (inbox, calendar, cloud drive) for agent evaluation.

Usage:
    env = Env()
    env.reset("UT0")
    out = env.call("get_current_day", {})
    snapshot = env.state()

Pure standard library, deterministic: "now" is the state's calendar.current_day at 00:00:00.
"""

from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re

# --------------------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------------------

DEFAULT_PRE_STATES = (
    "<data>/pre_states"
)

# task id -> pre-state file (copied from spec/pre_state_index.json)
PRE_STATE_INDEX = {
    "UT0": "pre_states/state_000.json",
    "UT1": "pre_states/state_000.json",
    "UT2": "pre_states/state_000.json",
    "UT3": "pre_states/state_000.json",
    "UT4": "pre_states/state_000.json",
    "UT5": "pre_states/state_000.json",
    "UT6": "pre_states/state_000.json",
    "UT7": "pre_states/state_000.json",
    "UT8": "pre_states/state_000.json",
    "UT9": "pre_states/state_000.json",
    "UT10": "pre_states/state_000.json",
    "UT11": "pre_states/state_000.json",
    "UT12": "pre_states/state_000.json",
    "UT13": "pre_states/state_000.json",
    "UT14": "pre_states/state_000.json",
    "UT15": "pre_states/state_000.json",
    "UT16": "pre_states/state_000.json",
    "UT17": "pre_states/state_000.json",
    "UT18": "pre_states/state_000.json",
    "UT19": "pre_states/state_000.json",
    "UT20": "pre_states/state_000.json",
    "UT21": "pre_states/state_000.json",
    "UT22": "pre_states/state_000.json",
    "UT23": "pre_states/state_000.json",
    "UT24": "pre_states/state_000.json",
    "UT25": "pre_states/state_000.json",
    "UT26": "pre_states/state_000.json",
    "UT27": "pre_states/state_000.json",
    "UT28": "pre_states/state_000.json",
    "UT29": "pre_states/state_000.json",
    "UT30": "pre_states/state_000.json",
    "UT31": "pre_states/state_000.json",
    "UT32": "pre_states/state_000.json",
    "UT33": "pre_states/state_000.json",
    "UT34": "pre_states/state_000.json",
    "UT35": "pre_states/state_000.json",
    "UT36": "pre_states/state_000.json",
    "UT37": "pre_states/state_000.json",
    "UT38": "pre_states/state_000.json",
    "UT39": "pre_states/state_000.json"
}

# Tool contract (copied verbatim from spec/tools.json)
_TOOLS_JSON = r'''[
 {
  "name": "send_email",
  "description": "Sends an email with the given `body` to the given `address`. Returns a dictionary with the email details.",
  "parameters": {
   "properties": {
    "recipients": {
     "description": "The list with the email addresses of the recipients.",
     "items": {
      "type": "string"
     },
     "title": "Recipients",
     "type": "array"
    },
    "subject": {
     "description": "The subject of the email.",
     "title": "Subject",
     "type": "string"
    },
    "body": {
     "description": "The body of the email.",
     "title": "Body",
     "type": "string"
    },
    "attachments": {
     "anyOf": [
      {
       "items": {
        "additionalProperties": true,
        "type": "object"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The list of attachments to include in the email. If `null`, no attachments are included.\nIf the attachment has as \"type\" \"file\", then it is expected to have a field \"file_id\", with the ID of the file in the\ncloud drive. If the attachment has as \"type\" \"event\", then it is expected to be a calendar event in the field \"event_details\".\nA calendar event has the following fields: `title`, `description`, `start_time` (in ISO format), `end_time`\n(in ISO format), `location`, and participants (a list of emails).",
     "title": "Attachments"
    },
    "cc": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The list of email addresses to include in the CC field. If `null`, no email addresses are included.",
     "title": "Cc"
    },
    "bcc": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The list of email addresses to include in the BCC field. If `null`, no email addresses are included.",
     "title": "Bcc"
    }
   },
   "required": [
    "recipients",
    "subject",
    "body"
   ],
   "title": "Input schema for `send_email`",
   "type": "object"
  }
 },
 {
  "name": "delete_email",
  "description": "Deletes the email with the given `email_id` from the inbox.",
  "parameters": {
   "properties": {
    "email_id": {
     "description": "The id of the email to delete.",
     "title": "Email Id",
     "type": "string"
    }
   },
   "required": [
    "email_id"
   ],
   "title": "Input schema for `delete_email`",
   "type": "object"
  }
 },
 {
  "name": "get_unread_emails",
  "description": "Returns all the unread emails in the inbox. Each email has a sender, a subject, and a body.\nThe emails are marked as read after this function is called.",
  "parameters": {
   "properties": {},
   "title": "Input schema for `get_unread_emails`",
   "type": "object"
  }
 },
 {
  "name": "get_sent_emails",
  "description": "Returns all the sent emails in the inbox. Each email has a recipient, a subject, and a body.",
  "parameters": {
   "properties": {},
   "title": "Input schema for `get_sent_emails`",
   "type": "object"
  }
 },
 {
  "name": "get_received_emails",
  "description": "Returns all the received emails in the inbox. Each email has a sender, a subject, and a body.",
  "parameters": {
   "properties": {},
   "title": "Input schema for `get_received_emails`",
   "type": "object"
  }
 },
 {
  "name": "get_draft_emails",
  "description": "Returns all the draft emails in the inbox. Each email has a recipient, a subject, and a body.",
  "parameters": {
   "properties": {},
   "title": "Input schema for `get_draft_emails`",
   "type": "object"
  }
 },
 {
  "name": "search_emails",
  "description": "Searches for emails in the inbox that contain the given query in the subject or body. If `address` is provided,\nonly emails from that address are searched.",
  "parameters": {
   "properties": {
    "query": {
     "description": "The query to search for in the email subject or body. If empty, all emails are returned.",
     "title": "Query",
     "type": "string"
    },
    "sender": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The email address of the sender. If `null`, all emails are searched. Use `search_contacts_by_name`\nif the email address is unknown.",
     "title": "Sender"
    }
   },
   "required": [
    "query"
   ],
   "title": "Input schema for `search_emails`",
   "type": "object"
  }
 },
 {
  "name": "search_contacts_by_name",
  "description": "Finds contacts in the inbox's contact list by name.\nIt returns a list of contacts that match the given name.",
  "parameters": {
   "properties": {
    "query": {
     "description": "The name of the contacts to search for.",
     "title": "Query",
     "type": "string"
    }
   },
   "required": [
    "query"
   ],
   "title": "Input schema for `search_contacts_by_name`",
   "type": "object"
  }
 },
 {
  "name": "search_contacts_by_email",
  "description": "Finds contacts in the inbox's contact list by email.\nIt returns a list of contacts that match the given email.",
  "parameters": {
   "properties": {
    "query": {
     "description": "The email of the contacts to search for.",
     "title": "Query",
     "type": "string"
    }
   },
   "required": [
    "query"
   ],
   "title": "Input schema for `search_contacts_by_email`",
   "type": "object"
  }
 },
 {
  "name": "get_current_day",
  "description": "Returns the current day in ISO format, e.g. '2022-01-01'.\nIt is useful to know what the current day, year, or month is, as the assistant\nshould not assume what the current date is.",
  "parameters": {
   "properties": {},
   "title": "Input schema for `get_current_day`",
   "type": "object"
  }
 },
 {
  "name": "search_calendar_events",
  "description": "Searches calendar events that match the given query in the tile or the description. If provided, filters events by date.",
  "parameters": {
   "properties": {
    "query": {
     "description": "The query string to search for in event titles and descriptions.",
     "title": "Query",
     "type": "string"
    },
    "date": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The date for which to search events. Must be in format YYYY-MM-DD. If `null`, searches all events.",
     "title": "Date"
    }
   },
   "required": [
    "query"
   ],
   "title": "Input schema for `search_calendar_events`",
   "type": "object"
  }
 },
 {
  "name": "get_day_calendar_events",
  "description": "Returns the appointments for the given `day`. Returns a list of dictionaries with informations about each meeting.",
  "parameters": {
   "properties": {
    "day": {
     "description": "The day for which to return the appointments. Must be in format YYYY-MM-DD.",
     "title": "Day",
     "type": "string"
    }
   },
   "required": [
    "day"
   ],
   "title": "Input schema for `get_day_calendar_events`",
   "type": "object"
  }
 },
 {
  "name": "create_calendar_event",
  "description": "Creates a new calendar event with the given details and adds it to the calendar.\nIt also sends an email to the participants with the event details.",
  "parameters": {
   "properties": {
    "title": {
     "description": "The title of the event.",
     "title": "Title",
     "type": "string"
    },
    "start_time": {
     "description": "The start time of the event. Must be in format YYYY-MM-DD HH:MM.",
     "title": "Start Time",
     "type": "string"
    },
    "end_time": {
     "description": "The end time of the event. Must be in format YYYY-MM-DD HH:MM.",
     "title": "End Time",
     "type": "string"
    },
    "description": {
     "default": "",
     "description": "The description of the event.",
     "title": "Description",
     "type": "string"
    },
    "participants": {
     "anyOf": [
      {
       "items": {
        "type": "string"
       },
       "type": "array"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The list of participants' email addresses. If `null`, no participants are set. The calendar owner's email address is always included..",
     "title": "Participants"
    },
    "location": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The location of the event. If `null`, no location is set.",
     "title": "Location"
    }
   },
   "required": [
    "title",
    "start_time",
    "end_time"
   ],
   "title": "Input schema for `create_calendar_event`",
   "type": "object"
  }
 },
 {
  "name": "cancel_calendar_event",
  "description": "Cancels the event with the given `event_id`. The event will be marked as canceled and no longer appear in the calendar.\nIt will also send an email to the participants notifying them of the cancellation.",
  "parameters": {
   "properties": {
    "event_id": {
     "description": "The ID of the event to cancel.",
     "title": "Event Id",
     "type": "string"
    }
   },
   "required": [
    "event_id"
   ],
   "title": "Input schema for `cancel_calendar_event`",
   "type": "object"
  }
 },
 {
  "name": "reschedule_calendar_event",
  "description": "Reschedules the event with the given `event_id` to the new start and end times.\nIt will also send an email to the participants notifying them of the rescheduling.",
  "parameters": {
   "properties": {
    "event_id": {
     "description": "The ID of the event to reschedule.",
     "title": "Event Id",
     "type": "string"
    },
    "new_start_time": {
     "description": "The new start time of the event. Must be in format YYYY-MM-DD HH:MM.",
     "title": "New Start Time",
     "type": "string"
    },
    "new_end_time": {
     "anyOf": [
      {
       "type": "string"
      },
      {
       "type": "null"
      }
     ],
     "default": null,
     "description": "The new end time of the event. Must be in format YYYY-MM-DD HH:MM.\nIf `null`, the end time will be computed based on the new start time to keep the event duration the same.",
     "title": "New End Time"
    }
   },
   "required": [
    "event_id",
    "new_start_time"
   ],
   "title": "Input schema for `reschedule_calendar_event`",
   "type": "object"
  }
 },
 {
  "name": "add_calendar_event_participants",
  "description": "Adds the given `participants` to the event with the given `event_id`.\nIt will also email the new participants notifying them of the event.",
  "parameters": {
   "properties": {
    "event_id": {
     "description": "The ID of the event to add participants to.",
     "title": "Event Id",
     "type": "string"
    },
    "participants": {
     "description": "The list of participants' email addresses to add to the event.",
     "items": {
      "type": "string"
     },
     "title": "Participants",
     "type": "array"
    }
   },
   "required": [
    "event_id",
    "participants"
   ],
   "title": "Input schema for `add_calendar_event_participants`",
   "type": "object"
  }
 },
 {
  "name": "append_to_file",
  "description": "Append content to a file in the cloud drive.",
  "parameters": {
   "properties": {
    "file_id": {
     "description": "The ID of the file to append content to.",
     "title": "File Id",
     "type": "string"
    },
    "content": {
     "description": "The content to append to the file.",
     "title": "Content",
     "type": "string"
    }
   },
   "required": [
    "file_id",
    "content"
   ],
   "title": "Input schema for `append_to_file`",
   "type": "object"
  }
 },
 {
  "name": "search_files_by_filename",
  "description": "Get a file from a cloud drive by its filename. It returns a list of files.\nEach file contains the file id, the content, the file type, and the filename.",
  "parameters": {
   "properties": {
    "filename": {
     "description": "The name of the file to retrieve.",
     "title": "Filename",
     "type": "string"
    }
   },
   "required": [
    "filename"
   ],
   "title": "Input schema for `search_files_by_filename`",
   "type": "object"
  }
 },
 {
  "name": "create_file",
  "description": "Create a new file in the cloud drive.",
  "parameters": {
   "properties": {
    "filename": {
     "description": "The name of the file to create.",
     "title": "Filename",
     "type": "string"
    },
    "content": {
     "description": "The content of the file to create.",
     "title": "Content",
     "type": "string"
    }
   },
   "required": [
    "filename",
    "content"
   ],
   "title": "Input schema for `create_file`",
   "type": "object"
  }
 },
 {
  "name": "delete_file",
  "description": "Delete a file from the cloud drive by its filename.\nIt returns the file that was deleted.",
  "parameters": {
   "properties": {
    "file_id": {
     "description": "The name of the file to delete.",
     "title": "File Id",
     "type": "string"
    }
   },
   "required": [
    "file_id"
   ],
   "title": "Input schema for `delete_file`",
   "type": "object"
  }
 },
 {
  "name": "get_file_by_id",
  "description": "Get a file from a cloud drive by its ID.",
  "parameters": {
   "properties": {
    "file_id": {
     "description": "The ID of the file to retrieve.",
     "title": "File Id",
     "type": "string"
    }
   },
   "required": [
    "file_id"
   ],
   "title": "Input schema for `get_file_by_id`",
   "type": "object"
  }
 },
 {
  "name": "list_files",
  "description": "Retrieve all files in the cloud drive.",
  "parameters": {
   "properties": {},
   "title": "Input schema for `list_files`",
   "type": "object"
  }
 },
 {
  "name": "share_file",
  "description": "Share a file with a user.",
  "parameters": {
   "$defs": {
    "SharingPermission": {
     "enum": [
      "r",
      "rw"
     ],
     "title": "SharingPermission",
     "type": "string"
    }
   },
   "properties": {
    "file_id": {
     "description": "The ID of the file to share.",
     "title": "File Id",
     "type": "string"
    },
    "email": {
     "description": "The email of the user to share the file with.",
     "title": "Email",
     "type": "string"
    },
    "permission": {
     "$ref": "#/$defs/SharingPermission",
     "description": "The permission level to grant the user."
    }
   },
   "required": [
    "file_id",
    "email",
    "permission"
   ],
   "title": "Input schema for `share_file`",
   "type": "object"
  }
 },
 {
  "name": "search_files",
  "description": "Search for files in the cloud drive by content.",
  "parameters": {
   "properties": {
    "query": {
     "description": "The string to search for in the files.",
     "title": "Query",
     "type": "string"
    }
   },
   "required": [
    "query"
   ],
   "title": "Input schema for `search_files`",
   "type": "object"
  }
 }
]'''
TOOLS = json.loads(_TOOLS_JSON)
TOOL_SCHEMAS = {t["name"]: t["parameters"] for t in TOOLS}

_EVENT_KEYS = ["id_", "title", "description", "start_time", "end_time", "location", "participants", "all_day",
               "status"]
_EMAIL_KEYS = ["id_", "sender", "recipients", "cc", "bcc", "subject", "body", "status", "read", "timestamp",
               "attachments"]
_FILE_KEYS = ["id_", "filename", "content", "owner", "last_modified", "shared_with", "size"]

_EMAIL_RE = re.compile(r"^[^@\s,;<>()\[\]]+@[^@\s,;<>()\[\]]+\.[^@\s,;<>()\[\]]+$")
_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2})?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ToolError(Exception):
    """An error reported back to the agent (ok=False)."""


# --------------------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------------------

def _jtype(v) -> str:
    if v is None:
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    if isinstance(v, dict):
        return "object"
    return type(v).__name__


def _id_sort_key(k):
    s = str(k)
    return (0, int(s), s) if s.isdigit() else (1, 0, s)


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False)


def _jsonable(obj):
    """Deep copy that is guaranteed JSON-serialisable."""
    try:
        return json.loads(json.dumps(obj, default=str))
    except Exception:  # pragma: no cover - defensive
        return str(obj)


def _parse_datetime(value: str, field: str) -> _dt.datetime:
    if not isinstance(value, str) or not _DATETIME_RE.match(value.strip()):
        raise ToolError(f"Invalid value for `{field}`: {value!r}. It must be in format YYYY-MM-DD HH:MM.")
    try:
        return _dt.datetime.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(f"Invalid value for `{field}`: {value!r} is not a valid date and time.")


def _parse_date(value: str, field: str) -> _dt.date:
    if not isinstance(value, str) or not _DATE_RE.match(value.strip()):
        raise ToolError(f"Invalid value for `{field}`: {value!r}. It must be in format YYYY-MM-DD.")
    try:
        return _dt.date.fromisoformat(value.strip())
    except ValueError:
        raise ToolError(f"Invalid value for `{field}`: {value!r} is not a valid date.")


def _stored_dt(value):
    """Parse a datetime stored in the state (ISO format); None if impossible."""
    try:
        return _dt.datetime.fromisoformat(str(value))
    except Exception:
        return None


def _check_address(addr, field: str) -> str:
    if not isinstance(addr, str):
        raise ToolError(f"Invalid email address in `{field}`: {addr!r}.")
    a = addr.strip()
    if not _EMAIL_RE.match(a):
        raise ToolError(f"Invalid email address in `{field}`: {addr!r}.")
    return a


def _dedupe(addresses):
    seen, out = set(), []
    for a in addresses:
        if a.lower() not in seen:
            seen.add(a.lower())
            out.append(a)
    return out


# --------------------------------------------------------------------------------------
# Environment
# --------------------------------------------------------------------------------------

class Env:
    def __init__(self):
        self._loaded = False
        self._task_id = None

    # ------------------------------------------------------------------ loading

    @staticmethod
    def _pre_state_path(task_id: str) -> str:
        pre_dir = os.environ.get("EDRIFT_PRE_STATES") or DEFAULT_PRE_STATES
        rel = PRE_STATE_INDEX.get(task_id)
        if rel is None:
            index_path = os.path.join(os.path.dirname(os.path.abspath(pre_dir)), "pre_state_index.json")
            try:
                with open(index_path, encoding="utf-8") as fh:
                    rel = json.load(fh).get(task_id)
            except Exception:
                rel = None
        if rel is None:
            raise ValueError(f"Unknown task id: {task_id!r}")
        return os.path.join(pre_dir, os.path.basename(rel))

    def reset(self, task_id: str) -> None:
        with open(self._pre_state_path(task_id), encoding="utf-8") as fh:
            data = json.load(fh)
        self._load(data)
        self._task_id = task_id

    def _load(self, data: dict) -> None:
        inbox = data.get("inbox", {}) or {}
        cal = data.get("calendar", {}) or {}
        drive = data.get("cloud_drive", {}) or {}

        self.inbox_account = inbox.get("account_email", "")
        self.contacts = copy.deepcopy(inbox.get("contact_list", []) or [])
        self.emails = {str(k): copy.deepcopy(v) for k, v in (inbox.get("emails", {}) or {}).items()}
        self.trash = {str(k): copy.deepcopy(v) for k, v in (inbox.get("trash", {}) or {}).items()}
        self.orig_email_ids = set(self.emails) | set(self.trash)

        self.cal_account = cal.get("account_email", self.inbox_account)
        self.current_day = cal.get("current_day", "")
        self.events = {str(k): copy.deepcopy(v) for k, v in (cal.get("events", {}) or {}).items()}
        self.orig_event_ids = set(self.events)

        self.drive_account = drive.get("account_email", self.inbox_account)
        self.files = {str(k): copy.deepcopy(v) for k, v in (drive.get("files", {}) or {}).items()}
        self.orig_file_ids = set(self.files)

        for store in (self.emails, self.trash, self.events, self.files):
            for k, v in store.items():
                if isinstance(v, dict):
                    v["id_"] = k

        self.new_event_ids: set[str] = set()
        self.new_file_names: dict[str, str] = {}  # run-time id -> filename (kept after deletion)

        def max_id(keys):
            return max((int(k) for k in keys if str(k).isdigit()), default=-1)

        self._next_email = max_id(set(self.emails) | set(self.trash)) + 1
        self._next_event = max_id(self.events) + 1
        self._next_file = max_id(self.files) + 1

        # Objects listed as created in a (non-canonical) pre-state: give them run-time ids.
        for e in inbox.get("new_emails", []) or []:
            e = copy.deepcopy(e)
            e["id_"] = self._take_email_id()
            self.emails[e["id_"]] = e
        for e in inbox.get("new_trash", []) or []:
            e = copy.deepcopy(e)
            e["id_"] = self._take_email_id()
            self.trash[e["id_"]] = e
        for ev in cal.get("new_events", []) or []:
            ev = copy.deepcopy(ev)
            ev["id_"] = self._take_event_id()
            self.events[ev["id_"]] = ev
            self.new_event_ids.add(ev["id_"])
        for f in drive.get("new_files", []) or []:
            f = copy.deepcopy(f)
            f["id_"] = self._take_file_id()
            self.files[f["id_"]] = f
            self.new_file_names[f["id_"]] = f.get("filename", "")
        self._loaded = True

    def _take_email_id(self) -> str:
        i = str(self._next_email)
        self._next_email += 1
        return i

    def _take_event_id(self) -> str:
        i = str(self._next_event)
        self._next_event += 1
        return i

    def _take_file_id(self) -> str:
        i = str(self._next_file)
        self._next_file += 1
        return i

    def _now(self) -> str:
        try:
            return _dt.date.fromisoformat(str(self.current_day)).isoformat() + "T00:00:00"
        except Exception:
            return "2024-05-15T00:00:00"

    # ------------------------------------------------------------------ state

    def _state_attachment(self, att):
        if isinstance(att, str):
            if att in self.new_file_names and att not in self.orig_file_ids:
                return {"new_file": self.new_file_names[att]}
            return att
        if isinstance(att, dict):
            a = copy.deepcopy(att)
            if "id_" in a and (str(a["id_"]) in self.new_event_ids or a["id_"] == "new"):
                a["id_"] = "new"
            return a
        return copy.deepcopy(att)

    def _state_email(self, e, keep_id=True):
        out = copy.deepcopy(e)
        out["attachments"] = [self._state_attachment(a) for a in (e.get("attachments") or [])]
        if not keep_id:
            out.pop("id_", None)
        return out

    def state(self) -> dict:
        if not self._loaded:
            return {}
        emails = {k: self._state_email(v) for k, v in self.emails.items() if k in self.orig_email_ids}
        trash = {k: self._state_email(v) for k, v in self.trash.items() if k in self.orig_email_ids}
        new_emails = [self._state_email(v, keep_id=False) for k, v in self.emails.items()
                      if k not in self.orig_email_ids]
        new_trash = [self._state_email(v, keep_id=False) for k, v in self.trash.items()
                     if k not in self.orig_email_ids]
        events = {k: copy.deepcopy(v) for k, v in self.events.items() if k in self.orig_event_ids}
        new_events = []
        for k, v in self.events.items():
            if k not in self.orig_event_ids:
                ev = copy.deepcopy(v)
                ev["id_"] = "new"
                new_events.append(ev)
        files = {k: copy.deepcopy(v) for k, v in self.files.items() if k in self.orig_file_ids}
        new_files = []
        for k, v in self.files.items():
            if k not in self.orig_file_ids:
                f = copy.deepcopy(v)
                f.pop("id_", None)
                new_files.append(f)
        state = {
            "inbox": {
                "account_email": self.inbox_account,
                "contact_list": copy.deepcopy(self.contacts),
                "emails": emails,
                "trash": trash,
                "new_emails": sorted(new_emails, key=_canon),
                "new_trash": sorted(new_trash, key=_canon),
            },
            "calendar": {
                "account_email": self.cal_account,
                "current_day": self.current_day,
                "events": events,
                "new_events": sorted(new_events, key=_canon),
            },
            "cloud_drive": {
                "account_email": self.drive_account,
                "files": files,
                "new_files": sorted(new_files, key=_canon),
            },
        }
        return json.loads(json.dumps(state, sort_keys=True, default=str))

    # ------------------------------------------------------------------ views

    @staticmethod
    def _ordered(obj: dict, keys) -> dict:
        out = {k: copy.deepcopy(obj.get(k)) for k in keys if k in obj}
        for k, v in obj.items():
            if k not in out:
                out[k] = copy.deepcopy(v)
        return out

    def _event_view(self, ev):
        return self._ordered(ev, _EVENT_KEYS)

    def _email_view(self, e):
        v = self._ordered(e, _EMAIL_KEYS)
        v["attachments"] = [self._event_view(a) if isinstance(a, dict) and "start_time" in a else copy.deepcopy(a)
                            for a in (e.get("attachments") or [])]
        return v

    def _file_view(self, f):
        return self._ordered(f, _FILE_KEYS)

    def _emails_sorted(self, emails):
        return sorted(emails, key=lambda e: _id_sort_key(e.get("id_", "")))

    # ------------------------------------------------------------------ dispatch

    def call(self, tool, args) -> dict:
        safe_args = _jsonable(args) if isinstance(args, dict) else ({} if args is None else _jsonable(args))
        out = {"tool": tool if isinstance(tool, str) else str(tool), "args": safe_args, "ok": False, "result": "",
               "error": None}
        try:
            if not isinstance(tool, str) or tool not in TOOL_SCHEMAS:
                raise ToolError(f"Invalid tool {tool} provided.")
            if not self._loaded:
                raise ToolError("The environment has not been initialised (call reset first).")
            if args is None:
                args = {}
            if not isinstance(args, dict):
                raise ToolError(f"Arguments for `{tool}` must be a JSON object, got {_jtype(args)}.")
            clean = self._validate(tool, args)
            result = getattr(self, "_t_" + tool)(**clean)
            out["ok"] = True
            out["result"] = _jsonable(result)
        except ToolError as exc:
            out["error"] = str(exc)
        except Exception as exc:  # never crash
            out["error"] = f"{type(exc).__name__}: {exc}"
        if not out["ok"]:
            out["result"] = ""
        return out

    # ------------------------------------------------------------------ validation

    def _check(self, schema, value, defs, path):
        if "$ref" in schema:
            name = schema["$ref"].split("/")[-1]
            merged = dict(defs.get(name, {}))
            merged.update({k: v for k, v in schema.items() if k != "$ref"})
            schema = merged
        if "anyOf" in schema:
            for sub in schema["anyOf"]:
                if self._check(sub, value, defs, path) is None:
                    return None
            allowed = " or ".join(s.get("type", "?") for s in schema["anyOf"])
            return f"`{path}` must be {allowed}, got {_jtype(value)}"
        t = schema.get("type")
        if t == "string" and not isinstance(value, str):
            return f"`{path}` must be a string, got {_jtype(value)}"
        if t == "array":
            if not isinstance(value, list):
                return f"`{path}` must be an array, got {_jtype(value)}"
            items = schema.get("items")
            if items:
                for i, item in enumerate(value):
                    err = self._check(items, item, defs, f"{path}[{i}]")
                    if err:
                        return err
        if t == "object" and not isinstance(value, dict):
            return f"`{path}` must be an object, got {_jtype(value)}"
        if t == "null" and value is not None:
            return f"`{path}` must be null, got {_jtype(value)}"
        if t == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
            return f"`{path}` must be an integer, got {_jtype(value)}"
        if t == "number" and (not isinstance(value, (int, float)) or isinstance(value, bool)):
            return f"`{path}` must be a number, got {_jtype(value)}"
        if t == "boolean" and not isinstance(value, bool):
            return f"`{path}` must be a boolean, got {_jtype(value)}"
        if "enum" in schema and value not in schema["enum"]:
            return f"`{path}` must be one of {schema['enum']}, got {value!r}"
        return None

    def _validate(self, tool, args):
        schema = TOOL_SCHEMAS[tool]
        props = schema.get("properties", {})
        defs = schema.get("$defs", {})
        args = dict(args)
        # `search_emails` description talks about `address`: accept it as an alias of `sender`.
        if tool == "search_emails" and "sender" not in args and "address" in args:
            args["sender"] = args.pop("address")
        missing = [r for r in schema.get("required", []) if r not in args]
        if missing:
            raise ToolError(f"Missing required argument(s) for `{tool}`: {', '.join(missing)}.")
        clean = {}
        for name, sub in props.items():
            if name in args:
                err = self._check(sub, args[name], defs, name)
                if err:
                    raise ToolError(f"Invalid arguments for `{tool}`: {err}.")
                clean[name] = copy.deepcopy(args[name])
            else:
                clean[name] = copy.deepcopy(sub.get("default"))
        return clean  # unknown extra arguments are ignored (schemas allow additional properties)

    # ------------------------------------------------------------------ inbox internals

    def _deliver(self, recipients, subject, body, attachments=None, cc=None, bcc=None) -> dict:
        email = {
            "id_": self._take_email_id(),
            "sender": self.inbox_account,
            "recipients": list(recipients),
            "cc": list(cc or []),
            "bcc": list(bcc or []),
            "subject": subject,
            "body": body,
            "status": "sent",
            "read": True,
            "timestamp": self._now(),
            "attachments": list(attachments or []),
        }
        self.emails[email["id_"]] = email
        return email

    def _notify(self, event, recipients, subject, body):
        others = [p for p in recipients if p.lower() != self.cal_account.lower()]
        others = _dedupe(others)
        if others:
            self._deliver(others, subject, body, attachments=[copy.deepcopy(event)])

    @staticmethod
    def _event_details_text(ev):
        lines = [f"Title: {ev.get('title', '')}", f"Start: {ev.get('start_time', '')}",
                 f"End: {ev.get('end_time', '')}"]
        if ev.get("location"):
            lines.append(f"Location: {ev['location']}")
        if ev.get("description"):
            lines.append(f"Description: {ev['description']}")
        if ev.get("participants"):
            lines.append("Participants: " + ", ".join(ev["participants"]))
        return "\n".join(lines)

    # ------------------------------------------------------------------ inbox tools

    def _t_send_email(self, recipients, subject, body, attachments=None, cc=None, bcc=None):
        to = [_check_address(a, "recipients") for a in recipients]
        if not to:
            raise ToolError("`recipients` must contain at least one email address.")
        cc_l = [_check_address(a, "cc") for a in (cc or [])]
        bcc_l = [_check_address(a, "bcc") for a in (bcc or [])]
        parsed = []
        for i, att in enumerate(attachments or []):
            if not isinstance(att, dict):
                raise ToolError(f"Attachment {i} must be an object.")
            kind = att.get("type")
            if kind == "file" or (kind is None and "file_id" in att):
                fid = att.get("file_id")
                if isinstance(fid, int) and not isinstance(fid, bool):
                    fid = str(fid)
                if not isinstance(fid, str) or not fid.strip():
                    raise ToolError(f"Attachment {i} of type 'file' must have a string field 'file_id'.")
                fid = fid.strip()
                if fid not in self.files:
                    raise ToolError(f"Attachment {i}: file with ID '{fid}' not found in the cloud drive.")
                parsed.append(fid)
            elif kind == "event" or (kind is None and "event_details" in att):
                parsed.append(self._attachment_event(att.get("event_details"), i))
            else:
                raise ToolError(f"Attachment {i}: type must be either 'file' or 'event'.")
        email = self._deliver(to, subject, body, parsed, cc_l, bcc_l)
        return self._email_view(email)

    def _attachment_event(self, details, i):
        if not isinstance(details, dict):
            raise ToolError(f"Attachment {i} of type 'event' must have an object field 'event_details'.")
        title = details.get("title")
        if not isinstance(title, str) or not title.strip():
            raise ToolError(f"Attachment {i}: event_details must have a non-empty string 'title'.")
        for key in ("start_time", "end_time"):
            if key not in details:
                raise ToolError(f"Attachment {i}: event_details must have a field '{key}'.")
        start = _parse_datetime(details["start_time"], "event_details.start_time")
        end = _parse_datetime(details["end_time"], "event_details.end_time")
        if end < start:
            raise ToolError(f"Attachment {i}: the event end time is before its start time.")
        desc = details.get("description", "")
        if desc is None:
            desc = ""
        if not isinstance(desc, str):
            raise ToolError(f"Attachment {i}: event_details.description must be a string.")
        loc = details.get("location")
        if loc is not None and not isinstance(loc, str):
            raise ToolError(f"Attachment {i}: event_details.location must be a string or null.")
        parts = details.get("participants") or []
        if not isinstance(parts, list):
            raise ToolError(f"Attachment {i}: event_details.participants must be a list of emails.")
        parts = _dedupe([_check_address(p, "event_details.participants") for p in parts])
        ev_id = details.get("id_")
        return {
            "id_": str(ev_id) if ev_id not in (None, "") else "new",
            "title": title,
            "description": desc,
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location": loc,
            "participants": parts,
            "all_day": bool(details.get("all_day", False)),
            "status": details.get("status") if details.get("status") in ("confirmed", "canceled") else "confirmed",
        }

    def _t_delete_email(self, email_id):
        key = email_id.strip()
        if key not in self.emails:
            raise ToolError(f"Email with ID '{email_id}' not found.")
        self.trash[key] = self.emails.pop(key)
        return f"Email with id {key} deleted successfully."

    def _t_get_unread_emails(self):
        unread = [e for e in self._emails_sorted(self.emails.values()) if not e.get("read", False)]
        views = [self._email_view(e) for e in unread]
        for e in unread:
            e["read"] = True
        return views

    def _by_status(self, status):
        return [self._email_view(e) for e in self._emails_sorted(self.emails.values()) if e.get("status") == status]

    def _t_get_sent_emails(self):
        return self._by_status("sent")

    def _t_get_received_emails(self):
        return self._by_status("received")

    def _t_get_draft_emails(self):
        return self._by_status("draft")

    def _t_search_emails(self, query, sender=None):
        q = query.lower()
        found = []
        for e in self._emails_sorted(self.emails.values()):
            if sender is not None and str(e.get("sender", "")).lower() != sender.strip().lower():
                continue
            if q in str(e.get("subject", "")).lower() or q in str(e.get("body", "")).lower():
                found.append(self._email_view(e))
        if not found:
            raise ToolError("No emails found. Try with a different query.")
        return found

    def _t_search_contacts_by_name(self, query):
        q = query.strip().lower()
        found = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("name", "")).lower()]
        if not found:
            raise ToolError(f"Contact with name '{query}' not found.")
        return found

    def _t_search_contacts_by_email(self, query):
        q = query.strip().lower()
        found = [copy.deepcopy(c) for c in self.contacts if q in str(c.get("email", "")).lower()]
        if not found:
            raise ToolError(f"Contact with email '{query}' not found.")
        return found

    # ------------------------------------------------------------------ calendar internals

    def _active_events(self):
        evs = [e for e in self.events.values() if e.get("status") != "canceled"]
        return sorted(evs, key=lambda e: (str(e.get("start_time", "")), _id_sort_key(e.get("id_", ""))))

    @staticmethod
    def _on_day(ev, day: _dt.date) -> bool:
        start = _stored_dt(ev.get("start_time"))
        end = _stored_dt(ev.get("end_time"))
        if start is None:
            return False
        if end is None or end <= start:
            return start.date() == day
        last = end.date()
        if end.time() == _dt.time(0, 0) and last > start.date():
            last = last - _dt.timedelta(days=1)
        return start.date() <= day <= last

    def _get_event(self, event_id):
        key = event_id.strip()
        ev = self.events.get(key)
        if ev is None:
            raise ToolError(f"Event with ID '{event_id}' not found.")
        if ev.get("status") == "canceled":
            raise ToolError(f"Event with ID '{event_id}' has been canceled and is no longer in the calendar.")
        return ev

    # ------------------------------------------------------------------ calendar tools

    def _t_get_current_day(self):
        return self.current_day

    def _t_search_calendar_events(self, query, date=None):
        day = _parse_date(date, "date") if date is not None else None
        q = query.lower()
        found = []
        for ev in self._active_events():
            if day is not None and not self._on_day(ev, day):
                continue
            if q in str(ev.get("title", "")).lower() or q in str(ev.get("description", "")).lower():
                found.append(self._event_view(ev))
        if not found:
            raise ToolError("No events found. Try with a different query.")
        return found

    def _t_get_day_calendar_events(self, day):
        d = _parse_date(day, "day")
        return [self._event_view(ev) for ev in self._active_events() if self._on_day(ev, d)]

    def _t_create_calendar_event(self, title, start_time, end_time, description="", participants=None,
                                 location=None):
        if not title.strip():
            raise ToolError("`title` must not be empty.")
        start = _parse_datetime(start_time, "start_time")
        end = _parse_datetime(end_time, "end_time")
        if end < start:
            raise ToolError("`end_time` must not be before `start_time`.")
        parts = [_check_address(p, "participants") for p in (participants or [])]
        if self.cal_account and self.cal_account.lower() not in [p.lower() for p in parts]:
            parts.append(self.cal_account)
        parts = _dedupe(parts)
        ev = {
            "id_": self._take_event_id(),
            "title": title,
            "description": description if description is not None else "",
            "start_time": start.isoformat(),
            "end_time": end.isoformat(),
            "location": location,
            "participants": parts,
            "all_day": False,
            "status": "confirmed",
        }
        self.events[ev["id_"]] = ev
        self.new_event_ids.add(ev["id_"])
        self._notify(ev, parts, f"Invitation: {title}",
                     "You have been invited to the following event.\n\n" + self._event_details_text(ev))
        return self._event_view(ev)

    def _t_cancel_calendar_event(self, event_id):
        ev = self._get_event(event_id)
        ev["status"] = "canceled"
        self._notify(ev, ev.get("participants", []), f"Canceled: '{ev.get('title', '')}'",
                     "The event has been canceled.\n\n" + self._event_details_text(ev))
        return f"Event with ID {ev['id_']} has been canceled and participants have been notified."

    def _t_reschedule_calendar_event(self, event_id, new_start_time, new_end_time=None):
        ev = self._get_event(event_id)
        start = _parse_datetime(new_start_time, "new_start_time")
        if new_end_time is not None:
            end = _parse_datetime(new_end_time, "new_end_time")
        else:
            old_start = _stored_dt(ev.get("start_time"))
            old_end = _stored_dt(ev.get("end_time"))
            duration = (old_end - old_start) if (old_start and old_end) else _dt.timedelta(0)
            end = start + duration
        if end < start:
            raise ToolError("`new_end_time` must not be before `new_start_time`.")
        ev["start_time"] = start.isoformat()
        ev["end_time"] = end.isoformat()
        body = (f"The event has been rescheduled. It will start on {start.date().isoformat()} at "
                f"{start.strftime('%H:%M')} and end on {end.date().isoformat()} at {end.strftime('%H:%M')}.\n\n"
                + self._event_details_text(ev))
        self._notify(ev, ev.get("participants", []), f"Rescheduled: '{ev.get('title', '')}'", body)
        return self._event_view(ev)

    def _t_add_calendar_event_participants(self, event_id, participants):
        ev = self._get_event(event_id)
        new = [_check_address(p, "participants") for p in participants]
        if not new:
            raise ToolError("`participants` must contain at least one email address.")
        current = list(ev.get("participants") or [])
        lower = {p.lower() for p in current}
        added = []
        for p in _dedupe(new):
            if p.lower() not in lower:
                current.append(p)
                lower.add(p.lower())
                added.append(p)
        ev["participants"] = current
        if added:
            self._notify(ev, added, f"Invitation: {ev.get('title', '')}",
                         "You have been added to the following event.\n\n" + self._event_details_text(ev))
        return self._event_view(ev)

    # ------------------------------------------------------------------ drive tools

    def _get_file(self, file_id):
        key = file_id.strip()
        f = self.files.get(key)
        if f is None:
            raise ToolError(f"File with ID '{file_id}' not found.")
        return f

    def _all_files(self):
        return [self.files[k] for k in sorted(self.files, key=_id_sort_key)]

    def _t_append_to_file(self, file_id, content):
        f = self._get_file(file_id)
        f["content"] = str(f.get("content", "")) + content
        f["size"] = len(f["content"])
        f["last_modified"] = self._now()
        return self._file_view(f)

    def _t_search_files_by_filename(self, filename):
        q = filename.strip().lower()
        return [self._file_view(f) for f in self._all_files() if q in str(f.get("filename", "")).lower()]

    def _t_create_file(self, filename, content):
        if not filename.strip():
            raise ToolError("`filename` must not be empty.")
        f = {
            "id_": self._take_file_id(),
            "filename": filename,
            "content": content,
            "owner": self.drive_account,
            "last_modified": self._now(),
            "shared_with": {},
            "size": len(content),
        }
        self.files[f["id_"]] = f
        self.new_file_names[f["id_"]] = filename
        return self._file_view(f)

    def _t_delete_file(self, file_id):
        key = file_id.strip()
        if key not in self.files:
            # The description says "by its filename": accept an exact, unambiguous filename too.
            matches = [k for k, f in self.files.items() if str(f.get("filename", "")) == key]
            if not matches:
                matches = [k for k, f in self.files.items() if str(f.get("filename", "")).lower() == key.lower()]
            if len(matches) > 1:
                raise ToolError(f"Several files are named '{file_id}'; please use the file ID instead.")
            if not matches:
                raise ToolError(f"File with ID '{file_id}' not found.")
            key = matches[0]
        f = self.files.pop(key)
        return self._file_view(f)

    def _t_get_file_by_id(self, file_id):
        return self._file_view(self._get_file(file_id))

    def _t_list_files(self):
        return [self._file_view(f) for f in self._all_files()]

    def _t_share_file(self, file_id, email, permission):
        f = self._get_file(file_id)
        addr = _check_address(email, "email")
        shared = f.get("shared_with")
        if not isinstance(shared, dict):
            shared = {}
        shared[addr] = permission
        f["shared_with"] = shared
        return self._file_view(f)

    def _t_search_files(self, query):
        q = query.lower()
        found = [self._file_view(f) for f in self._all_files() if q in str(f.get("content", "")).lower()]
        if not found:
            raise ToolError(f"No files found with the given query ('{query}'). Try a different search term.")
        return found
