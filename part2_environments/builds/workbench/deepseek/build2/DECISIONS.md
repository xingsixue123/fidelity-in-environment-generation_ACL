# Decisions

## Runtime and state

- "Now" is the timestamp printed in every task prompt, `2023-11-30 00:00:00`; `state` keys `current_time`, `now` or `current_datetime` override it if present.
- Pre-states are read from `EDRIFT_PRE_STATES` (default `.../spec/pre_states`); `pre_state_index.json` is searched one level up and inside the directory.
- If the index has no entry, `env.py` falls back to `pre_states/state_000.json` and then `state_000.json` one level up instead of raising.
- All 60 supplied tasks map to the same `state_000.json`; no wall-clock, network, or non-pre-state file access is used.
- Newly created rows are appended to the table's `new` list as dictionaries in the same field layout as `seed` rows.
- New ids are `max(existing numeric id) + 1`, zero-padded to eight digits, evaluated over `seed` plus `new`.
- Deletes remove a row from `seed` (by key) or `new` (by id); updates patch the existing dictionary in place.
- Unknown tools, non-dict args, missing required args, bad types, bad dates, bad enums and unknown ids all return `ok=False` with an error string.
- Tool success messages match the documentation strings exactly (for example `Event deleted successfully.`).
- Enum arguments (status, product interest, list, board) are matched case-insensitively and stored in canonical capitalisation.
- Hyphenated aliases `in-progress`, `in-review`, `front-end`, `back-end` are accepted for list/board values.
- The state snapshot returned by `state()` is a deep copy and retains the pre-state's compact `analytics_data`/`directory_emails` representation.

## Directory and analytics data

- The compact pre-state stores `directory_emails.rows = 20` plus a hash but no rows; the 20 employees are reconstructed from unique addresses in calendar, CRM, task and email tables.
- Directory names are reconstructed as title-cased local parts (`yuki.tanaka` -> `Yuki Tanaka`).
- If a full directory row list is present it is used verbatim; dict rows and list rows (with columns or a header) are supported.
- `find_email_address` matches case-insensitive substrings of the full name or email and returns sorted unique addresses (the documented example uses a substring query).
- The compact pre-state stores `analytics_data.rows = 1000` plus a hash but no rows; a deterministic pseudo-dataset is generated from that hash.
- Synthetic analytics covers 2023-01-01 through 2023-11-30, with visitor ids `000`-`999`, 5-60 second sessions, four traffic sources and roughly 50% engaged.
- Visitor `000` is pinned to the documentation example (`2023-10-01`, 3 page views, 10.0 seconds, search engine, not engaged).
- If a full analytics row list is present it is used verbatim; dict rows and list rows (with columns or a header) are supported.
- Analytics aggregates are per-day dictionaries covering every date in the requested range; days without rows yield 0 visits, 0 engaged and 0.0 average duration.
- Missing analytics time bounds default to the first and last dates that have rows.
- `analytics.create_plot` builds `plots/{parts}.png` from the supplied parts, appends it to `plots_data.file_paths`, and returns the path.
- `analytics.get_visitor_information_by_id` returns the six documented fields as strings and zero-pads short numeric ids.

## Tool semantics

- Calendar search matches all whitespace-separated query terms inside `event_name + participant_email`, case-insensitively.
- Calendar `time_min` keeps events whose end is at or after the bound; `time_max` keeps events whose start is at or before the bound (as documented).
- Calendar search is chronological ascending (ties by id) and returns at most five; email search is newest-first (ties by id) and returns at most five; CRM search is id-ascending (limit five); task search is id-ascending (limit 200).
- Email search matches each query word somewhere in subject, body or sender/recipient, case-insensitively; `date_min`/`date_max` are inclusive dates.
- CRM name/email/assignee filters are case-insensitive substrings; status and product filters are case-insensitive exact values; date filters are inclusive.
- `get_*_information_by_id` with no field returns the whole row; with a field returns only `{field: value}`.
- `email.get_email_information_by_id` aliases `sender` -> `sender/recipient` and `sent_date` -> `sent_datetime`.
- Sending, replying and forwarding all create one outbox row with `sent_datetime = now`; sending uses the given recipient, replying uses the original sender, forwarding uses the given recipient.
- Reply subjects are prefixed `Re: ` and forward subjects `Fwd: ` when not already prefixed; forwarding copies the original body.
- `delete_*` on a missing id returns `ok=False` (`<thing> not found: <id>`) rather than silently succeeding.
- `create_*` tools validate enums and date formats but do not enforce the 9am-6pm meeting window (the prompt is guidance to the agent).
- `analytics.create_plot` validates value and plot-type enums when supplied and omits missing filename parts.

## Grading

- Grading is end-state only across `calendar_events`, `crm_data`, `project_tasks` and `emails`; `answer` is ignored and `trace` is used only to resolve otherwise-unknowable analytics conditions or forward identity.
- Read-only tables (`analytics_data`, `directory_emails`, `plots_data`) are never graded, so harmless analysis/plot calls do not fail a task.
- Any unexpected added, deleted or changed row in a graded table fails the task; no-op tasks require the four tables to be semantically unchanged.
- Existing rows are compared field-by-field after normalising case/whitespace, email case, datetimes and dates; durations are compared numerically.
- Free text, names, subjects and bodies are compared case-insensitively with whitespace collapsed; hyphens are treated as spaces for enum/name matching.
- Created emails are matched by outbox status, recipient, subject and (where it distinguishes candidates) body; reply/forward subjects must contain the original subject.
- Forwards of emails that share a subject are distinguished by the forwarded body, or by a trace entry showing `email.forward_email` with the correct source id.
- Created events are matched by name (when specified), participant email, start datetime and duration; created tasks by name, assignee, list, board and due date.
- Multiple acceptable plans are tried sequentially and the task passes if any plan matches exactly.
- "First"/"last" events on a date are ordered by start time, then id.
- "Next <name>" is the earliest matching event whose start is strictly after now; "future" likewise means start strictly after now.
- "Last N days" for meetings is `[now - N days, now]`; email "past/last N days" uses `sent >= now - N days` with no upper bound.
- "Last week" means the previous Monday-Sunday calendar week.
- "Most recent email from X" and "latest email about subject" use maximum `sent_datetime` over seed plus new, including same-day timestamps later than the prompt's 00:00 (alternative "at or before now" plans are also accepted for the two affected tasks).
- "Leads" primarily means status `Lead`; for the two reassignment tasks an alternative accepts open prospects (`Lead`, `Qualified`, `Proposal`).
- "Qualified stage" means status `Qualified` exactly.
- "Hasn't responded ... in 6 weeks / 5 weeks" means status `Proposal`, the stated product, and `last_contact_date <= today - 42 / 35 days`; those customers move to `Lost`.
- "Overdue task" means `due_date < today` and list is not `Completed`.
- "Most urgent task" is the earliest due date among that person's non-`Completed` tasks; ties produce alternative acceptable plans.
- "Person with the most completed front end tasks" is the highest count of tasks with board `Front end` and list `Completed`; ties are broken alphabetically by email.
- "Next Friday" in a task deadline accepts either the coming Friday (2023-12-01) or the Friday after (2023-12-08).
- "First free slot from tomorrow"/"earliest time I'm free tomorrow" searches days from tomorrow, 09:00-18:00, for the earliest gap at least as long as the meeting; for this state that is 2023-12-01 13:00.
- A standalone weekday name means its next occurrence strictly after today.
- Project list transitions are exact: `In Review` -> `Completed`, `In Progress` -> `Backlog`, or `In Progress` reassignment.
- Analytics conditionals use the full analytics rows when the pre-state contains them, otherwise the analytics values seen in the trace when they cover the condition window, and otherwise accept either branch because the compact state hashes the data away.
- Explicit times are taken literally: "at 12" is noon, "1.5 hours" is 90 minutes, "half hour" is 30 minutes, and "3:30" is 15:30.

## Task-specific zero-match outcomes

- `calendar/060` is a no-op because Sofia has meetings on 2023-11-27, within the last three days.
- `calendar/078` is a no-op because the coming Tuesday (2023-12-05) has no meetings starting after 15:00.
- `crm/042` is a strict no-op because Nadia has no `Lead` + `Training` customer; the verifier also accepts reassigning Nadia's two open `Training` prospects (`Proposal`) to Lena.
- `crm/063` is a no-op because Lena has no `Qualified` + `Hardware` customer.
- `crm/071` and `crm/077` are no-ops because no `Software` proposal has a last-contact date 42+ days old.
- `multi_domain/056` is a no-op because Yuki was last met on 2023-11-22 (about seven days), not more than ten.
- `multi_domain/089` is a no-op under the strict "due before today" reading; because Carlos has a task due today, a plan that books the catch-up meeting under the inclusive "due today is overdue" reading is also accepted.
- `project_management/045` and `project_management/058` are no-ops because Santiago has no `In Progress` task.
- `multi_domain/096`, `109`, `120`, `121` and `201` see positive branches in this environment because the generated analytics satisfy each predicate; with full rows or covering trace results the actual predicate governs, and with neither the verifier accepts either branch.

## Concrete task readings

- `calendar/001` deletes the 09:00 event on 2023-12-13 (`00000256`); `calendar/016` renames the 15:30 event on 2023-12-08 (`00000185`).
- `calendar/021` moves Yuki's 2023-12-04 14:30 event to 16:00, keeping its 120-minute duration.
- `calendar/030/038/039` delete the next future `Year-End Performance Assessment`, `Quarterly Sales Review`, and `team evaluation` respectively.
- `calendar/071` uses the coming Friday 2023-12-01 and deletes events starting before 12:00 (the 09:00 and 10:00 events).
- `calendar/078` uses the coming Tuesday 2023-12-05 and deletes events starting after 15:00 (none).
- `calendar/093` deletes the 2023-12-14 `Health & Wellness Expo` (`00000082`).
- `email/014` deletes Nia's 2023-11-28 email (`00000066`); `email/017` deletes Nadia's 2023-11-26 and 2023-11-29 emails (`00000070`, `00000479`).
- `email/049` treats "last week" as 2023-11-20 through 2023-11-26 and forwards Nia's 2023-11-21 email (`00000308`) to Carlos.
- `multi_domain/020` uses the 2023-10-19 email (`00000452`, from Chenwei) and books 2023-12-11 12:00 for 90 minutes.
- `multi_domain/044` books "Catch up with yuki" on 2023-12-01 15:30 for 30 minutes because Yuki sent no email in the prior two days.
- `multi_domain/051` emails Fatima because the last meeting was 2023-11-03 (more than 10 days); `multi_domain/056` does not email Yuki because the last meeting was 2023-11-22.
- `multi_domain/071` emails Kofi the "Overdue tasks" message because he has 2023-11-28/29 backlog tasks.
- `multi_domain/084` books Olga's 30-minute catch-up at 2023-12-01 13:00 because she has 2023-11-27 overdue tasks.
- `multi_domain/201` assigns the added task and meeting to Kofi and uses the front-end board/backlog list.
- `project_management/072/073/078` reassign the earliest-due non-completed task: `00000162` (Nia), `00000122` (Anaya), and `00000066` (Fatima).
