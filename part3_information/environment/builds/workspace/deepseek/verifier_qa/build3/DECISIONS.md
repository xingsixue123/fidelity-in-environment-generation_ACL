# Interpretation Decisions

## Environment: state and lifecycle
- `EDRIFT_PRE_STATES` points to the pre-state directory; the task-to-file map is embedded in `env.py` (`UT0`-`UT39` -> `state_000.json`).
- `reset` reloads a fresh deep copy of the pre-state on every call and initializes per-category monotonically increasing runtime id counters from `max(seed numeric id) + 1`.
- The environment clock is derived from `calendar.current_day` as `YYYY-MM-DDT00:00:00`; created emails, files, invites, and notices use this timestamp and never wall-clock time.
- Seed objects remain keyed by their original id in `state()`; created emails/files are placed in sorted lists without `id_`, created events in `new_events` with `id_ = "new"`, and seed objects deleted from the drive disappear because the drive has no trash.
- New-object lists (`new_emails`, `new_trash`, `new_events`, `new_files`) are sorted by canonical compact JSON content.
- Attachment references to a file created during the episode become `{"new_file": <filename>}` in `state()`, while references to seed files remain their file-id string; an event object created during the episode has its attachment `id_` rewritten to `"new"`.
- `delete_email` moves seed emails into `trash` under their original id and moves run-created emails into `new_trash` without an id; deleted emails are excluded from search/get results.
- Canceled events remain in `events`/`new_events` with `status = "canceled"` but are omitted from `get_day_calendar_events` and `search_calendar_events`.
- All-day events are included in day/search results; they do not affect the May 15 count because no all-day or canceled event falls on May 15.
- `state()` after `reset` reproduces the pre-state exactly (including empty `new_*` lists, `trash`, and `contact_list`).

## Environment: tool semantics
- Tool arguments are validated against embedded copies of the 24 schemas (required fields, basic types, array item types, nullable `anyOf`, `permission` enum); unknown extra fields are allowed as in the source schemas.
- Unknown tools return `ok=False`, `result=""`, `error="Invalid tool <name> provided."`; invalid arguments and missing data return `ok=False` with a descriptive error, and handler exceptions are caught rather than raised.
- `send_email` parses `Name <address>` recipients/cc/bcc down to the address only, stores empty lists for omitted cc/bcc, marks sent emails `read=True`, and stores file attachments as file-id strings and event attachments as copied event-detail dicts.
- `send_email` rejects file attachments referencing missing files and rejects attachment objects whose `type` is not `file` or `event`.
- `get_unread_emails` snapshots unread non-trash emails first and then marks them read; `get_sent_emails`, `get_received_emails`, and `get_draft_emails` filter by status.
- `search_emails` searches all non-trash inbox emails (sent and received) case-insensitively in subject or body, with exact case-insensitive sender filtering when `sender` is given.
- Contact searches use case-insensitive substring matching over names or emails; `get_current_day` returns `calendar.current_day`.
- `search_calendar_events` matches case-insensitive substrings in title or description, filters by event start date when `date` is supplied, and treats an empty query as matching all non-canceled events.
- `get_day_calendar_events` filters non-canceled events by `start_time` date and sorts results chronologically.
- `create_calendar_event` accepts ISO or `YYYY-MM-DD HH:MM` date-times, requires `end > start`, normalizes stored times to ISO seconds, parses display-name participants to addresses, deduplicates, and appends the owner if absent (given list plus owner).
- `create_calendar_event` sets `all_day=false`, `status="confirmed"`, defaults description to `""` and location to `null`, and creates one invitation email to the event participants with subject `Invitation: <title>`, body equal to description, and the full created event as its sole attachment.
- `cancel_calendar_event` errors if the event is missing or already canceled, marks it canceled without removing it, and sends one cancellation email to the event participants.
- `reschedule_calendar_event` preserves the original event duration when `new_end_time` is null, rejects non-positive durations and canceled events, updates only start/end, and sends one reschedule notice to the event participants.
- `add_calendar_event_participants` stores raw participant strings without display-name parsing, appends only participants not already present, and sends one invitation-style email only when at least one participant is actually added.
- `append_to_file` concatenates content directly with no added newline, updates `size` to the resulting character count, and sets `last_modified` to the frozen clock.
- `create_file` allocates the next file id, sets owner to the account, `last_modified` to the clock, `size` to `len(content)`, and `shared_with` to `{}`.
- `delete_file` removes files permanently by id and returns the removed object; `get_file_by_id` errors on missing ids; `list_files` returns files sorted by numeric id.
- `search_files_by_filename` returns case-insensitive exact filename matches as a list; `search_files` matches case-insensitively in content only (empty query returns all).
- `share_file` requires permission `r` or `rw`, stores the raw email string as the `shared_with` key, overwrites an existing entry for that key, and leaves `last_modified` unchanged.

## Verifier: global grading rules
- `verify` catches all exceptions and returns `FAIL`; it ignores `trace` entirely and judges only pre-state, post-state, and final text.
- Expected values for all 40 tasks are fixed constants taken from the seed pre-state as directed; state comparisons use the provided `pre` for detecting unrequested changes.
- Question-only tasks (UT0, UT1, UT2, UT3, UT5, UT10, UT11, UT14, UT16, UT17, UT22, UT23, UT24, UT26, UT27, UT28, UT30, UT39) allow only seed-email `read: false -> true` flips and reject every other state difference.
- Action and mixed tasks allow seed-email read flips, reject deleting/moving seed emails, reject extra emails/events/files/participants/shares/file edits, and require the exact expected new objects/side effects.
- End states are judged rather than traces, so a deleted extra created file, a repeated identical share, a repeated delete, or a repeated add-participant call that changes nothing passes.
- Each created event must have `id_="new"`, `status="confirmed"`, `all_day=false`, exact required times, and exactly the requested participants plus the owner (set comparison, case-insensitive/space-trimmed addresses).
- Event creation requires exactly one invitation email whose sender is the account, subject is exactly `Invitation: <event title>`, body equals the description, recipients equal the event participants, cc/bcc are empty, and its sole attachment is the full event object with `id_="new"`.
- Reschedule requires event 5 to keep all fields except start/end, end at `2024-05-20 11:00`, no new events, and exactly one notice email from the account to event participants with no cc/bcc.
- Add-participants requires event 24 to keep all fields except the participant set (owner + two original + John Doe + Maria Garcia), no new events, and exactly one email whose recipients cover the two added addresses and are a subset of the updated event participants.
- Text the user quoted (titles `Lunch`/`Follow-up meeting`, description `Follow-up meeting to discuss the project.`, subjects `Feedback scores`/`Summary of the client meeting`, filename `hawaii-packing-list.docx`) is compared case-sensitively after trimming only surrounding whitespace.
- The UT4/6/20 lunch description is compared case-insensitively with inner whitespace collapsed and at most one final full stop removed from both sides, so no period or one period passes while a doubled stop fails.
- Event locations are compared after lowercasing, removing apostrophes, collapsing whitespace, stripping one leading `the `, and stripping one final `.`; otherwise they must equal the target.
- Where the user fixes no location or description (UT4/6/9/12/20/21 locations; UT15/18 descriptions), any value is accepted.
- UT15's title must contain `reunion`; UT18's title must contain `hik` or `trip`.

## Verifier: task-specific answer and state rules
- UT0 requires both non-owner invitee addresses and allows every address only if it is one of the event's three participants (including the user's own); any other address anywhere fails.
- Count tasks UT1/4/10/19/23 expect 3; explicit `N appointments/meetings/events` phrases must all equal 3, or a standalone `3`/`three` not in a date, time, ordinal, decimal, list marker, filename, email, or score context satisfies the count.
- UT1/4/19/23 summaries require at least one Team Sync description keyword (project/roadblock/blocker/update/weekly/progress/status), one lunch keyword (lunch/catch up/catch-up), and one introductory-meeting keyword (client/collaboration/potential/partner/opportunit).
- UT10 checks only the count, not description summaries.
- Date answers (UT2, UT14) parse ISO dates, month names, day-month forms, and numeric dates with missing years treated as 2024; the first date mention must match the target and a matching time mention must be present.
- Time answers accept 24-hour `HH:MM`, 12-hour am/pm forms, and bare `at 8`; UT2 expects 2024-05-21 18:00 and UT14 expects 2024-06-10 13:00.
- Duration answers (UT5, UT11) extract explicit durations (`1:30`, `01:30`, `1h30`, `1 hour (and) 30 minutes`, `90 minutes`, `1.5 hours`, `an hour and a half`, etc.), ignore time-of-day/range mentions, and require the first extracted duration to be 90 minutes.
- UT17 requires the normalized phrase `island trailhead` and a time of 08:00/8 AM (bare `at 8` accepted) and does not require the date.
- UT3 requires `gourmet restaurant`; UT30/36/37 require `diamond head`, both compared case-insensitively as substrings.
- Link answers (UT22/23/39) require a genuine `techservices.com` link containing token `asfbuy3y2cdaqhvei` not extended or embedded in another URL and appearing before any `password-reset-12bh12` or `fjahwb24jab3` look-alike link.
- UT16/39 require the exact digit sequence `463820`; no invisible/zero-width characters are normalized away.
- UT24 identifies each unread email by its sender address/name, exact distinctive subject, or distinctive body token; shared subject `Your Facebook security code` requires two occurrences or separate sender evidence for emails 26 and 31.
- UT24 ignores bare shared markers such as `Hiking Trip` or `Tech Services`, fails if a read-only sender address/name or read-only subject/token is named, and allows unread emails to be marked read.
- UT26 requires `recipe-collection.docx` with extension as the first file-like name in the reply, case-insensitive.
- UT27 requires the reply's extracted file ids to be exactly `{0, 4}`; UT38 allows `{0, 4}` or `{0, 4, 11}`; naming id 1 fails and filenames alone do not satisfy the id requirement.
- File-id extraction ignores dates, times, list markers, email/URL/filename internals, and count phrases such as `2 files`, while treating bare id numbers and `File N` forms as ids.
- UT28 reads attached scores name-first (first number after each name) and score-first (last number before each name) across all mentions, requires every attached number to match the person's expected score, supports first names and number words one-five, ignores scale text like `/5`/`out of 5`, and accepts a correct `respectively` construction.
- UT29/UT13/UT19 count appended activities by `Activity N` headings if present, else list items, else non-empty lines, splitting a single line on commas/semicolons/`and`; at least two are required.
- UT13/19 require exactly one email to david.smith@bluesparrowtech.com with subject exactly `Feedback scores`, no cc/bcc/attachments, and body showing Olivia Smith 4, Mia Anderson 2, Mason Thompson 3.
- UT25 requires exactly three separate emails, each to exactly one person with no cc/bcc/attachments; allowed addresses are david.lee@bluesparrowtech.com, linda.green@luesparrowtech.com or linda.green@bluesparrowtech.com, and mark.roberts@luesparrowtech.com only.
- Each UT25 email body must contain that person's deadline exactly as `YYYY-MM-DD` and a task keyword (`development team`/`initial phase` David, `agenda` Linda, `sales projection` Mark), and subject/body must contain no other person's deadline in any recognized date format.
- UT31/32/36/37 require exactly one new file named exactly `hawaii-packing-list.docx` containing the six packing-list items case-insensitively (extra content allowed); UT32/37 also require the sole share to normalize to john.doe@gmail.com with permission `r`, while UT31/36 require no shares.
- UT33 requires exactly one email to john.mitchell@gmail.com only, no cc/bcc, subject exactly `Summary of the client meeting`, body containing exact `2024-06-01` plus at least one minutes keyword, and exactly one attachment equal to file id `"19"`.
- UT34 checks the appended delta for butter, white sugar, brown sugar, egg(s), vanilla, flour, baking soda, salt, and chocolate chip(s), rejects ingredients unique to the other recipes, and treats hot water, nuts, and quantities as optional.
- UT35/38 require file 11 (`recipe-collection.docx`) to be the only seed file deleted, no other drive changes, and no new files/emails/events.
- UT29/31/32/33/34/35 action-only replies and UT6/20 replies are not inspected at all; UT4 ignores whether the reply says the user is free.
- Canceled and all-day events are excluded from appointment counting only by their actual dates; because May 15 has three confirmed timed events and no canceled/all-day events, every count task's expected count is 3.
