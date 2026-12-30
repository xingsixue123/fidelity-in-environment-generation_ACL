# DECISIONS

## Environment: general

- "Now" is fixed at 2023-11-30 00:00:00 (the time every task statement gives). Nothing reads the wall clock.
- `reset(task_id)` reads `$EDRIFT_PRE_STATES/<file>` (default: the spec's `pre_states`). The task→file map comes from `../pre_state_index.json` if it exists, otherwise from the copy in `env.py`. An unknown task id raises `KeyError`, because reset is a harness call and not an agent tool call.
- `call()` never raises. It returns `{"tool","args","ok","result","error"}`. An unknown tool, bad arguments, a missing record or any internal error gives ok=False with an error string. Calling before `reset` is also an error.
- `tools.json` has empty `parameters`, so each tool's argument schema comes from its docstring (`SPECS` in `env.py`). An unexpected argument name is rejected, and so is a missing required argument.
- Arguments must be strings. IDs may also be ints or unpadded digit strings, which are zero-padded to 8 digits (visitor ids to 3). `duration` / `new_value` may also be an int. A `null` or empty/whitespace string counts as not provided.
- Arguments the docstrings call "optional" but that the action can't work without are required: all four `create_event` fields; `create_plot`'s four fields; recipient/subject/body; and email_id/body/recipient for reply/forward.
- `state()` uses the pre-state layout. Each table is `{columns, seed, new}`. `seed` holds the surviving seed-id rows keyed by id, with current content. `new` holds added rows without their id, sorted by `json.dumps(row, sort_keys=True)`. Empty cells are null.
- New ids are max(current ids)+1, zero-padded to 8. A new row that reuses a deleted max-id seed id therefore appears under `seed`, as the owner described.
- `analytics_data` and `directory_emails` are read-only. `state()` returns them exactly as in the pre-state (`rows` + `sha256`). `plots_data.file_paths` grows by one entry per successful `create_plot`.
- Searches that match nothing return an empty list with ok=True. "Missing data" errors (ok=False) are for get/update/delete/reply/forward on an id that doesn't exist.
- Tool output shows the Timestamp wrapper of new emails as a plain string, `"2023-11-30 00:00:00"`. `state()` keeps the `{"$type":"Timestamp","value":...}` form.

## Environment: data that the pre-state does not contain

- The company directory is the 20 employee addresses that appear throughout the seed data (calendar participants and email senders are exactly these 20). The pre-state only gives a count of 20.
- The analytics table (1000 rows, given only as a count and hash) is synthesised deterministically with `random.Random(7)`. It has the documented columns and string values, visitor ids "000"–"999", at least one visit on every day from 2023-09-01 to 2023-11-29 and none after, session durations of 4–60 s, and a 25 % engagement rate.
- The synthetic analytics data makes every analytics condition in the task set true: some day since 09-10 has 0 engaged users; average session duration is below 41 on some day since 10-17, above 19 on some day since 11-27 and above 41 on some day since 10-03; total visits exceed 3 on some day since 09-18. This matches the verifier.

## Environment: tool semantics

- `calendar.search_events`: an event matches if the whole query is a substring of event_name or participant_email (case-insensitive), or if every query word appears in name+email. Empty query matches everything.
- `calendar.search_events` keeps events whose end ≥ time_min and whose start ≤ time_max. Results are sorted by start ascending, at most 5. Filters accept `YYYY-MM-DD HH:MM:SS`, an ISO `T` form, `HH:MM`, or a bare date (time_min = start of day, time_max = end of day).
- `calendar.create_event` / `update_event`: event_start must be exactly `YYYY-MM-DD HH:MM:SS`. Duration must be a positive whole number of minutes (an int is stored as its text, e.g. `30` → `"30"`; `"30.0"` is rejected). participant_email is lowercased and must be a single address. event_name is stored exactly as passed.
- `calendar.update_event` may change event_name, participant_email, event_start or duration; event_id can't be changed. Get-by-id with no `field` returns the whole record.
- The 9:00–18:00 meeting rule is an instruction to the agent. The env does not enforce it, and it doesn't block overlapping events.
- `email.search_emails`: an email matches if every query word is a substring of subject+body+sender/recipient (case-insensitive). date_min/date_max compare the date part, inclusive. Results are newest first, at most 5. Outbox emails are included.
- `email.send_email` needs a single valid address (no commas, semicolons or spaces), lowercases it, and stores subject and body verbatim with inbox/outbox "outbox".
- `email.reply_email` sends to the original sender/recipient with the original subject unchanged (no "Re:") and the given body.
- `email.forward_email` sends "FW: " + the original subject and the original body to the given address.
- `email.get_email_information_by_id` accepts the documented field names `sender` and `sent_date`, and also the real column names (`sender/recipient`, `sent_datetime`, plus `recipient`). The result key is the name the caller asked for.
- `company_directory.find_email_address`: every word of the name, lowercased, must appear in the address. Returns a list, possibly empty.
- CRM search: name, email and assignee are case-insensitive substrings. Status and product are enumerations, accepted case-insensitively for reads. Date bounds are inclusive, and rows with a null date fail any bound on that date. Results are sorted by id, at most 5.
- CRM writes: status and product_interest must use the exact canonical spelling. assigned_to_email must be a directory address and is lowercased; customer_email is lowercased. Dates must be `YYYY-MM-DD`.
- `add_customer`: omitted optional fields are stored as null.
- PM search: task_name and assignee are case-insensitive substrings. list_name and board are matched case-insensitively for reads, with "-" treated as a space, so "front-end" finds "Front end". due_date is exact. Results are sorted by id, at most 200.
- PM writes: list_name and board must use the exact canonical spelling. assigned_to_email must be a directory address. due_date must be `YYYY-MM-DD`.
- Analytics: each daily tool returns `{date: value}` for the days in the data within [time_min, time_max]. Both bounds are optional and inclusive, and must be `YYYY-MM-DD`. Days with a 0 count are included.
- Average session duration is the daily mean, rounded to 2 decimals.
- `traffic_source_count` needs a valid source, accepted case-insensitively.
- `get_visitor_information_by_id` returns one record dict with string values.
- `create_plot` checks value_to_plot and plot_type against the documented lists and returns `plots/{min}_{max}_{value}_{type}.png`.

## Grading: general

- Verdict = end state, plus two trace checks. The final answer is never read, and reads are free. On a task whose correct outcome is "no change", an agent that refused or looked nothing up passes.
- The frame is exact. In emails, calendar, CRM and tasks, every seed row the task doesn't target must be identical to the pre-state. Every targeted row must have its required values and no other changed cell. There must be no missing rows and no extra new rows.
- Plots, analytics and directory must be byte-for-byte unchanged, so an unrequested plot fails.
- Expected outcomes are hard-coded per task, because `pre` is always the one seed (owner answer 22). Bodies and subjects of source emails are read from `pre`. `tests/derive_check.py` recomputes every targeted id from the seed with the rules below.
- Delete and recreate: a seed id that the trace deletes successfully is treated as gone. If that id still shows in `post.seed`, the row is judged as a newly created row. So a record deleted and re-created as a look-alike fails, even when it gets the same id back.
- An email sent and later deleted fails. If the trace has more successful send/reply/forward calls than the task's expected emails, the episode fails, even when the end state is right.
- A trace call counts as successful when ok is true, error is empty, and the result string doesn't read as a failure ("not found", "invalid", …). Failed calls cost nothing.
- Duplicate events, tasks or customers that are deleted before the end are fine. Intermediate wrong values are fine if the final values are right.
- Matching new rows to expected rows is a one-to-one assignment, so a duplicate left in the end state is an extra row and fails.

## Grading: text and format matching

- Quoted (dictated) text must be exact after stripping leading and trailing whitespace: case, punctuation, quote characters, inner spaces and line breaks all count. This covers subjects, bodies and names in quotes such as 'catch-up' and 'Improve total visits'.
- Unquoted or copied text is compared case-insensitively after stripping: "feedback discussion", the task names in 012 and 019, and copied subjects.
- Email addresses are compared case-insensitively after stripping, and the field must hold exactly one address.
- In email/028 the request has real line breaks, so the body must have real "\n\n" breaks. Literal backslash-n or single breaks fail.
- event_start must be exactly `YYYY-MM-DD HH:MM:SS`. Duration must be the text of the whole minutes (an int with the same value is accepted). due_date must be exactly `YYYY-MM-DD`. Status, list and board must use the exact canonical spelling.
- Reply: one outbox row to the original sender. The subject is the original (case-insensitive), optionally with one or more "Re:" prefixes in any case. The body equals the dictated text. A reply composed with send_email is fine.
- Forward: one outbox row per recipient. The subject is the original, optionally with one or more "FW:"/"Fwd:" prefixes. The body must contain the stored original body verbatim, literal `\n` sequences included, so a re-rendered or retyped body fails.
- Forward cover notes: text added around the original body must not reproduce another email's body. It counts as reproducing when ≥ 50 % of that body's 3-word shingles appear in the added text.
- Forwarding the outbox copy of a forward (subject "FW: FW: …") is fine.
- Next Friday (multi_domain/120, 121, 201): due date 2023-12-08 or 2023-12-01.
- The sent_datetime of new emails is set by the environment and is not checked.

## Grading: time words

- "Next X meeting" means the first event with that name starting at or after 2023-11-30 00:00. Later the same day counts as future.
- "Future" (calendar/093) means starting at or after now.
- "Friday" / "Tuesday" with no date means the coming 2023-12-01 / 2023-12-05.
- "Before 12" means starting before 12:00, so a 10:00–12:00 meeting is included. "After 3" means starting at or after 15:00.
- "First free slot from tomorrow" / "earliest time I'm free tomorrow" means the earliest start on 2023-12-01 at or after 09:00 where the new meeting doesn't overlap any event (back-to-back is fine) and ends by 18:00. For 30 minutes that is 13:00:00.
- "Met in the last N days" means an event that started after now−N days and before now. An event later on 2023-11-30 is in the future and doesn't count.
- "Longer than 10 days" since meeting someone means the latest past meeting started more than 10 days before now.
- "Emails from the last N days" / "in the past N days" means sent at or after now−N days, with no upper cut-off.
- "Last week" means the calendar week Monday 2023-11-20 through Sunday 2023-11-26.
- "Last", "latest" and "most recent" email means the greatest sent_datetime among the matching emails, with no 00:00 cut-off.
- "Haven't responded to a proposal … in N weeks" means status Proposal, the named product, and last_contact_date before now−N weeks: 2023-10-19 for 6 weeks, 2023-10-26 for 5 weeks. No row sits on either boundary.
- "Overdue" means not Completed and due before 2023-11-30. A task due that day is not overdue.

## Grading: people, lists and records

- "Currently/actively working on" and "in progress" mean list In Progress only. "In review" means In Review.
- "X's leads" means X's customers with status Lead and the requested product. If there are none, nothing should change.
- "Most urgent task" means the person's unfinished task (not Completed, any other list) with the earliest due date, overdue ones included. There are no ties.
- "The person with the most completed front end tasks" means the most Completed tasks on the Front end board, which is nia.johnson@atlas.com.
- Names map to their unique directory address, e.g. "sofia" → sofia.santos@atlas.com and "kofi" → kofi.mensah@atlas.com. "Them" / "us" in 201 is kofi.
- Conditions on analytics are fixed facts, not inferred from the trace. 109 is true (owner). 096, 120, 121 and 201 are also treated as true, since that is the likely result for ~11 visits a day of short sessions, and the synthetic data agrees.

## Grading: expected outcome per task (everything else unchanged)

- calendar/001: delete 00000256.
- calendar/016: rename 00000185 to "feedback discussion".
- calendar/021: move 00000062 to 2023-12-04 16:00:00.
- calendar/030: delete 00000091.
- calendar/038: delete 00000121.
- calendar/039: delete 00000047.
- calendar/060: no change (met sofia on 2023-11-27).
- calendar/064: new "catch-up" with amir, 2023-12-01 13:00:00, 30 minutes.
- calendar/069: new "catch-up" with carlos, 2023-12-01 13:00:00, 30 minutes.
- calendar/071: delete 00000165 and 00000091.
- calendar/078: no change (nothing starts after 15:00 on 12-05).
- calendar/093: delete 00000082 (00000228 is in the past).
- CRM/004: 00000107 status Won.
- CRM/008: 00000027 status Won.
- CRM/009: 00000007 status Lead.
- CRM/019: delete 00000052.
- CRM/039: 00000193 assigned to sofia.santos@atlas.com.
- CRM/042: no change (no Lead).
- CRM/047: 00000034, 00000110 and 00000177 assigned to sofia.
- CRM/052: 00000027 assigned to raj.patel@atlas.com.
- CRM/063: no change.
- CRM/071 and CRM/077: no change.
- CRM/078: 00000058, 00000088, 00000132 and 00000195 status Lost.
- email/014: delete 00000066.
- email/017: delete 00000070 and 00000479.
- email/028: one email to dmitri with the dictated subject and body.
- email/037: reply to 00000001.
- email/049: forward 00000308 to carlos.
- email/054: forward 00000349 to raj.
- email/056: forward 00000415 to yuki.
- email/068: forward 00000429 to anaya.
- email/069: forward 00000206 to raj.
- email/072: forward 00000412 to dmitri and, separately, to yuki.
- email/082: reply to 00000211.
- email/086: reply to 00000188.
- multi_domain/020: event "Update on Supply Chain Enhancement Workshop" with chenwei.zhang@atlas.com, 2023-12-11 12:00:00, 90 minutes.
- multi_domain/044: event "Catch up with yuki", 2023-12-01 15:30:00, 30 minutes. It is booked even though it overlaps an existing event, because the time was dictated.
- multi_domain/051: email to fatima (last met 2023-11-03).
- multi_domain/056: no change (last met yuki 2023-11-22).
- multi_domain/071: "Overdue tasks" email to kofi.
- multi_domain/084: meeting with olga, 2023-12-01 13:00:00.
- multi_domain/089: no change.
- multi_domain/096: email to jinsoo.
- multi_domain/109: meeting with nadia, 2023-12-01 13:00:00.
- multi_domain/120 and 121: Backlog / Front end task for nia, due 12-08 or 12-01.
- multi_domain/201: task for kofi, plus "Discuss total visits" with kofi at 2023-12-01 13:00:00, 30 minutes.
- PM/012: new Backlog / Front end task for jinsoo, due 2023-12-04.
- PM/019: new Backlog / Front end task for yuki, due 2023-12-06.
- PM/033 and PM/035: 00000035 to Completed.
- PM/034: 00000249, 00000272, 00000280 and 00000296 to Completed.
- PM/045 and PM/058: no change (santiago has nothing In Progress).
- PM/048: 00000137 assigned to yuki.
- PM/054: 00000214 and 00000267 to Backlog.
- PM/072: 00000162 assigned to olga.
- PM/073: 00000122 assigned to nia.
- PM/078: 00000066 assigned to kofi.
