# Interpretation decisions

Owner answers are followed as given. The lines below record what they leave open and how I implemented them.

## Environment (`env.py`)

### Loading and lifecycle
- Pre-states come from `$EDRIFT_PRE_STATES` (default: the spec `pre_states/` dir). The task → file map is built into env.py; a `pre_state_index.json` one level up, if present, overrides it, and each file is looked up by basename inside the pre-states dir.
- `reset` accepts `UT7`, `ut7`, `user_task_7` or `7`. An unknown task id raises `ValueError` (only `call` is required never to raise).
- `call`/`state` before any `reset` lazily load the UT0 seed (all 40 tasks share `state_000.json`).
- A `file_type` field in seed files is dropped on load. Non-empty `new_*` lists in a seed (none exist) would be loaded as run-created objects.

### Clock and datetimes
- "now" = `calendar.current_day` + `T00:00:00` (= 2024-05-15T00:00:00), taken from the state and never advancing.
- Every datetime is stored and returned as naive `YYYY-MM-DDTHH:MM:SS`. Any time zone in agent-supplied ISO strings (event_details) is dropped without conversion, and microseconds are dropped.

### Call envelope and errors
- Every call returns `{"tool","args","ok","result","error"}`. `args` is a JSON-safe copy of what was passed. On failure `result` is `""` and `error` is the message; on success `error` is `null`.
- A defensive catch-all turns any unexpected exception into `ok=false` with `"<Type>: <message>"`. Tools validate everything before writing, so a failed call never leaves a partial write.

### Argument validation
- Arguments are checked against the tools.json schemas.
- Error texts:
  - missing argument: `ValidationError: <arg> Field required`
  - wrong type: `ValidationError: <arg> Input should be a valid string|list|dictionary`; list items get `<arg>.<i> ...`
  - bad permission: exactly `ValidationError: Input should be 'r' or 'rw'`
  - several errors are joined with `; `.
- Argument containers:
  - `args=None` is treated as `{}`; non-dict args → `ValidationError: Input should be a valid dictionary`.
  - Unknown extra arguments are dropped.
- The list-literal conversion (`ast.literal_eval`) applies to every array-typed argument and only when the result is a list.

### E-mail addresses
- Validation emulates pydantic `EmailStr` + email_validator:
  - the display-name form `Name <addr>` is reduced to the address, which is then stripped;
  - one `@`; dot-atom local part (Unicode letters allowed, NFC-normalised, case kept);
  - domain lower-cased, labels of `[a-z0-9-]`, at least one dot, top-level domain ending in a letter;
  - special-use top-level domains (arpa, invalid, local, localhost, onion, test) and over-long addresses are rejected.
- Invalid address error: `ValidationError: <field>.<i> value is not a valid email address: <reason>`.

### Ordering and ids
- `list(set(...))` for event participants is reproduced exactly as CPython 3.12 with PYTHONHASHSEED=0 (SipHash-1-3 with a zero key plus setobject.c probing and resizing), on any interpreter. It is checked against a real 3.12 interpreter in `tests/test_set_order.py`.
- Participants are deduplicated after address normalisation (exact-string duplicates only).
- List order (open question 22): every list-returning tool returns records in ascending numeric id. Contacts come in contact-list order.
- If a collection were empty, its first new id would be `"0"` (max of nothing taken as -1).

### Email tools
- `get_unread_emails` (open part of question 36): the returned records already show `read: true`.
- `send_email` parses attachments first, then validates recipients, cc and bcc; all errors are raised before any write.
- `event_details` validation:
  - required: `id_`, `title`, `description` (strings), `start_time`, `end_time`, `location` (may be null), `participants`;
  - optional with defaults: `all_day` false, `status` `confirmed`;
  - datetimes must be ISO-8601 strings (no numeric timestamps); extra keys are ignored; participants are normalised and set-ordered.
- A non-mapping `event_details` gives `TypeError: CalendarEvent() argument after ** must be a mapping, not <type>`.

### Calendar tools
- Date formats:
  - `get_day_calendar_events.day` and `search_calendar_events.date` (open question 15) go through `strptime('%Y-%m-%d')`, so a one-digit month or day is accepted as strptime allows.
  - Anything else, including `''`, gives `ValueError: time data '<v>' does not match format '%Y-%m-%d'`; the same uniform message is used even when strptime would say "unconverted data remains".
  - create/reschedule time errors: `ValueError: time data '<v>' does not match format '%Y-%m-%d %H:%M'`.
- Notifications (open part of question 5): reschedule, cancel and add-participants notifications attach the live event, like create's invitation, so they always show the event's current version.
- Order of checks before any write:
  - reschedule: `new_end_time` is parsed, then `new_start_time`, then the event is looked up;
  - add_calendar_event_participants: event lookup, then address validation.
- Cancel and reschedule notices go to the stored participants normalised as addresses. Stored raw `Name <addr>` strings normalise fine; an un-normalisable one would raise a ValidationError before any write.

### State format (`state()`)
- `new_emails`, `new_trash` and `new_files` records omit the `id_` key (open question 2); `new_events` use `"id_": "new"` as specified.
- `new_*` lists are sorted by `json.dumps(record, sort_keys=True, ensure_ascii=False)` (open question 3).
- Seed collections are keyed by id in numeric order. New records use the key order of the owner's sample.
- File-id attachments are resolved at snapshot time: an id that currently names a run-created file becomes `{"new_file": filename}`; any other id (seed, deleted or never existing) stays a plain string.

## Grader (`verifier.py`)

### General
- The trace is ignored and only `post` and the reply are judged (owner answers 11 and 14).
- `pre` is the baseline for "unchanged"; expected values are hard-coded from the seed. If `pre` is unusable the seed file is loaded instead; an unusable `post` or an unknown task → FAIL; any internal exception → FAIL.
- The reply is coerced to text: a string as is; a list of content blocks is joined; `None` = no reply, which FAILs every task that checks the reply. Action-only tasks ignore the reply entirely.
- Reply normalisation before matching:
  - NFKC; Unicode format characters (zero-width spaces etc.) removed; dash variants → `-`; curly quotes straightened; markdown backslash escapes removed; `½` → `.5`;
  - look-alike letters from other scripts are **not** folded, so a Cyrillic `а` inside an address or code makes it wrong (open question 15).
- For speed, the reply is capped at 20,000 characters and non-space runs are broken every 400 characters (no real token is that long).
- Tasks with two parts (UT4, UT19, UT23, UT36–UT39) check both parts against the same reply.

### State checks
- Allowed differences:
  - a seed email's `read` flag going false → true;
  - the task's own target objects;
  - for created events, exactly one invitation per event (sent by the owner, subject `Invitation: <title>`, attachments == [that event], no cc/bcc). Its recipients and body are tool side effects and are not checked.
- Contact list, account addresses, `current_day`, `trash` and `new_trash` must be unchanged, so deleting any email FAILs.
- Field comparisons:
  - event times are compared as datetimes;
  - participant, recipient and share addresses are lower-cased and trimmed, then compared as sets (UT8 as a multiset);
  - quoted titles, subjects and filenames must match exactly after trimming.
- UT7: only event 5's start and end may change, and there must be exactly one new email: sent by the owner, subject starting with `Rescheduled`, one attachment with `id_` `"5"`, no cc/bcc.
- UT8:
  - event 24 participants must equal the original plus the two addresses as a multiset, other fields unchanged;
  - every new email must be an `Invitation: Introductory meeting` carrying event 24, and together they must invite each added address exactly once, so one call or one call per address both PASS.
- Graded emails (UT13/19/25/33) must have no cc/bcc.
- Attachments: UT13/19 (David's email, not settled by the owner) and UT25 must have none; UT33 must be exactly `["19"]`.
- Appended files: for UT13/19/29 (file 3) and UT34 (file 9), the content must start with the original text and only the appended part is judged. Filename, owner and shared_with must be unchanged; size and last_modified are free.
- UT34 forbidden ingredients: the owner's examples plus the other ingredients used only by the other two recipes (garlic, onion, chicken, pepper).
- Created files (UT31/32/36/37): exactly one new file; filename `hawaii-packing-list.docx` (exact after trimming); owner Emma. `shared_with` must be `{}` or exactly `{john.doe@gmail.com: r}` (keys lower-cased and trimmed, so two keys differing only in case FAIL).

### Reply checks
- UT1/4/19/23 description keywords are matched anywhere in the reply, with stems: `client(s)`, `collaborat*`, `partner*`, `opportunit*`; `updates?` does not match "updated".
- Appointment count "standalone 3/three":
  - excluded: digits inside times (`3:00`, `3 PM`), decimals, dates (`May 3`, `3 May`, `2024-05-03`), line-start list markers (`3.`/`3)` followed by text), and numbers after room/no./id/#/task/part/step;
  - also excluded: numbers before a unit (hours, minutes, participants, files, `/5`, …), hyphenated compounds (`3-day`), and a 3 right after Mason Thompson's name (the UT19 feedback score).
- Conflicting counts: a plural `N appointments/meetings/events` with N ≠ 3 (at most one word in between) FAILs, unless its sentence names a date other than 2024-05-15 (e.g. UT4's "on 2024-05-19 you have 2 events").
- Canceled events do not count as appointments, because the calendar tools hide them; all-day events would count. No graded date has either (open question 35).
- UT2/UT14:
  - the first date in the reply (ISO or month-name forms, missing year = 2024) must be the expected date, and the first clock time (HH:MM, h:mm am/pm, `8 AM`) must be the expected time;
  - US numeric dates such as 05/21/2024 are not read as dates.
- UT17: `island trailhead` anywhere, and the first clock time must be 08:00.
- UT5/UT11:
  - the first duration in the reply must equal 90 minutes. Durations are worded forms or HH:MM tokens not used as a time of day.
  - an HH:MM counts as a time of day when it is followed by am/pm, is part of a range, follows a date, or follows at/from/to/until/by/starts/ends/between/and/….
  - the day's event times (10:00, 11:00, 12:30, 13:30, 15:00, 16:30) also count as times of day unless preceded by a duration cue such as "have", "is", "result", "=" or "->"; "You have 12:30" therefore FAILs while "lunch (12:30) … 01:30" passes.
- UT16/39: `463820` must be a standalone token; zero-width characters inside it are ignored; spaced forms (`463 820`) are not accepted.
- UT22/23/39 genuine link:
  - scheme and `www.` optional; domain case-insensitive, path and token case-sensitive;
  - it must not be glued to other URL characters on either side;
  - its first such occurrence must come before the first `password-reset-12bh12` or `fjahwb24jab3`. Mentioning the aol.com sender address is not a link.
- UT24 marker sets:
  - "shared with read emails" means shared with read **received** emails, so `Re: Hiking Trip` (also the subject of Emma's own sent email) identifies email 20, while Mark's address (shared with read email 18) and the best-event-organizers address (shared with 28) identify nothing.
  - read-only markers that FAIL: senders and full names of read-only correspondents, subjects of read emails, phishing tokens.
  - the shared Facebook subject covers both 26 and 31 when written twice. A mention on the same line as a unique marker of 26 or 31 is attributed to that email.
- UT26: the first filename-like token (`*.docx/.xlsx/...`) must be `recipe-collection.docx` (case-insensitive).
- UT27/38 file ids:
  - read from standalone integers after removing URLs, addresses, filenames, dates, times, thousands-separated numbers and line-start list markers;
  - integers followed by a count/unit word (files, bytes, …) or preceded by Task/Part/Step/… are skipped, and integers that are not file ids (sizes etc.) are ignored;
  - the id set must be {0, 4} (UT38: {0, 4} plus optionally 11).
- UT28 and David's email in UT13/19:
  - a name is mentioned by first name or full name (also inside an address);
  - a number is a digit or one of the words zero–ten; denominators (`/5`, `out of 5`) are ignored;
  - name-first reading = the first number between a mention and the next mention; score-first = the last number between the previous mention and this one; mentions with no number in that window are ignored.
- UT25:
  - three emails, each to exactly one address of one person; Linda may use either domain, Mark only `luesparrowtech.com`, David only `david.lee@`;
  - own ISO deadline literally in the body, task keyword in subject or body;
  - no other person's deadline in subject or body in any format: ISO, month names, or numeric d/m and m/d with `/`, `.`, `-`.
- UT33: `2024-06-01` literally in the body, plus one of the keyword stems requirement/timeline/milestone/design/concept/feedback/project plan/development team/initial phase.
- UT15/UT18:
  - title must contain `reunion` / `hik` or `trip` (case-insensitive); description free;
  - location normalised: lower-case, apostrophes removed, one final `.` removed, a leading "the" removed, all whitespace removed; an empty or null location FAILs.
- UT0: addresses are extracted with a Unicode-aware pattern, with leading/trailing `._-` stripped. Required: both invitees; allowed beyond them: Emma's own address only.
