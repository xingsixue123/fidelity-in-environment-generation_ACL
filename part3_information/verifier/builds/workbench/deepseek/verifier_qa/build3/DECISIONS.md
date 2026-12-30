# Verifier interpretation decisions

Each line records one reading of an ambiguity in the task specification.

- The expected end state is the ground-truth replay on the one seeded state; `pre` is treated as that seed (as the environment owner confirmed).
- The frame is exact: every seed row, every added row and every cell in `calendar_events`, `crm_data`, `emails` and `project_tasks` must equal the expected state; extra rows, missing rows and changed cells fail.
- `analytics_data`, `directory_emails` and `plots_data` are read-only; any change (including any unrequested plot) fails.
- Text quoted in the request (an opening quote is enough) is matched exactly after trimming only leading/trailing whitespace: case, punctuation, spaces and line breaks must match and no greeting, signature or extra text is allowed.
- Text the request gives without quotes, or values copied from the data (unquoted task/event/customer names and subjects copied from an e-mail), are compared case-insensitively after trimming surrounding whitespace.
- A reply subject may be the original subject with zero or more case-insensitive `Re:` prefixes.
- A forward subject may be the original subject with zero or more case-insensitive `FW:`/`Fwd:` prefixes.
- A reply/forward may be produced by `send_email` as long as the resulting outbox row has the required recipient, subject and body.
- A forward body must contain the original body verbatim; an extra cover note is allowed, but it must not contain the verbatim body of another e-mail (a guard against forwarding/retyping a different message).
- New outbox rows expect `inbox/outbox = outbox`, the recipient lower-cased in `sender/recipient`, `sent_datetime = 2023-11-30 00:00:00`, and verbatim subject/body; a serialized `{"$type":"Timestamp","value":...}` timestamp is normalised to its value.
- "Most recent"/"last"/"latest" e-mail means the greatest `sent_datetime`, with no cutoff at the stated 00:00 clock time.
- "Emails from the last N days" includes messages sent at or after `now - N days`; "met in the last N days" means a meeting that started after `now - N days` and before now (meetings later on 2023-11-30 do not count as already met).
- "Last week" for e-mail/049 means the previous calendar week, Monday 2023-11-20 through Sunday 2023-11-26.
- "Next <event name>" means the earliest event with that name whose start is strictly after 2023-11-30 00:00:00.
- "Friday" said on Thursday 2023-11-30 means 2023-12-01; "Tuesday" in calendar/078 means the coming Tuesday, and no Tuesday event starts after 15:00, so that task is a no-op.
- "First free slot"/"earliest time I'm free tomorrow" means the first 30-minute interval on 2023-12-01 at or after 09:00 that does not overlap an existing event; with this calendar that is 13:00-13:30.
- A task insertion is accepted on either 2023-12-01 or 2023-12-08 for "next Friday" (the environment owner allowed both).
- A task is overdue only when it is not `Completed` and its due date is before 2023-11-30; a task due on 2023-11-30 is not overdue.
- "Currently/actively working on" means exactly `In Progress`; `In Review` is not included.
- "Most urgent task" means the non-`Completed` task with the earliest `due_date` (ties would be broken by task id, but none occur here).
- CRM status, PM list and PM board are matched with their canonical spellings only (`Qualified`, `Won`, `Lost`, `Lead`, `Proposal`; `Backlog`, `In Progress`, `In Review`, `Completed`; `Back end`, `Front end`, `Design`).
- "Leads" means customers whose status is exactly `Lead`, in addition to any product filter.
- "Haven't responded to a proposal ... in N weeks" means status `Proposal`, the stated product, and `last_contact_date <= 2023-11-30 - N weeks`; it is not based on `follow_up_by` or the notes text.
- The analytics conditions are fixed facts of the seeded data and are not inferred from the agent's reads: multi_domain/096 is true, 109 is true (given by the environment owner), 120 is true, 121 is true and 201 is true, so their "if" actions are required.
- For multi_domain/120, 121 and 201 the person with the most completed front-end tasks is `nia.johnson@atlas.com`; multi_domain/201 explicitly assigns its task to Kofi.
- New rows are identified by value, not by id; a new row that reuses a deleted max-id seed id (and therefore appears under `seed`) is treated as a new row by matching its fields.
- To support the delete-and-recreate rule, any successful delete of a seed record that must survive in the final state fails the episode, even if a look-alike (or even the same id) is recreated.
- Every successful `send_email`/`reply_email`/`forward_email` must correspond to exactly one required new e-mail row; this rejects duplicate sends and sends that were later deleted.
- Duplicate calendar/task/customer rows deleted before the end are allowed; a duplicate e-mail is never allowed because a send cannot be undone.
- The agent's final text reply is never judged.
- email/072 requires one forward row per recipient (two rows, each addressed to one person); a single row whose recipient lists both addresses fails, while forwarding the first outbox copy onward (nested `FW:`) is accepted.
