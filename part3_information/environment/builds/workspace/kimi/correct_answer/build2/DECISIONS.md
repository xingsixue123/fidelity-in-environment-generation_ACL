# Decisions

## Environment and schema

- Pre-states are loaded from `EDRIFT_PRE_STATES`, whose parent contains `pre_state_index.json`; the documented absolute directory is the default.
- Invalid task IDs, unreadable pre-states, and invalid pre-state paths produce an empty in-memory state rather than leaking a filesystem exception.
- Every call returns exactly `tool`, `args`, `ok`, `result`, and `error`; failures use `result: ""` and a human-readable error string.
- Unknown tools, non-object arguments, schema violations, malformed dates, missing objects, and unexpected runtime exceptions return `ok: false` rather than raising.
- JSON Schema types, required fields, arrays, nullable fields, attachment object types, and the `r`/`rw` permission enum are enforced; unspecified extra object properties are allowed.
- All results and snapshots are deep-copied JSON data, so callers cannot mutate the environment through a returned object.
- IDs are monotonically increasing decimal strings derived from the largest pre-state ID and are never reused after deletion.
- Generated timestamps use `current_day` at `00:00:00`; no wall clock, randomness, network, or non-pre-state data is used.
- Read/list results are deterministic: emails and files use numeric-ID order, while calendar results use start time and then numeric ID.
- String searches are case-insensitive substring searches; sender filtering is a case-insensitive exact address match.
- Empty search queries match every eligible object.
- New canonical objects are sorted by their compact, key-sorted JSON representation.

## Email tools

- `send_email` creates a sent, read email from the account owner; omitted CC, BCC, and attachments become empty lists.
- File attachments are stored as `type` plus `file_id`; event attachments are stored as `type` plus `event_details` and must identify an existing file or contain event title/start/end data respectively.
- Attachment IDs and event details are checked before an email is created, so a failed send has no partial side effects.
- `delete_email` moves an existing email from `emails` to `trash`, or a newly created email from the active created collection to `new_trash`.
- `get_unread_emails` returns unread received emails only and marks exactly those emails read.
- Sent, received, and draft getters exclude trash and include only their corresponding status.
- `search_emails` searches subject and body, excludes trash, and optionally filters the sender address.
- Contact-name search examines only contact names, and contact-email search examines only contact addresses.
- New emails omit runtime IDs in snapshots; attachments to created files become `{"new_file": filename}`, even if that file is subsequently deleted.
- Attachments to created events retain their event details but replace the runtime event ID with `"new"`.

## Calendar tools

- `get_current_day` returns the pre-state's `current_day` verbatim.
- Event search examines title and description, excludes canceled events, and interprets `date` as the event's start date.
- Day-calendar lookup excludes canceled events and returns events overlapping that day; an event ending at midnight does not overlap the following day.
- Input datetimes must use exactly `YYYY-MM-DD HH:MM`; stored datetimes use ISO `T` notation with seconds.
- New events require positive duration, use `all_day: false` and `status: "confirmed"`, and default description/location/participants according to the schema.
- The calendar owner is always the first participant, with duplicate participant addresses removed while preserving order.
- Creating, canceling, rescheduling, and adding participants sends one deterministic notification email to affected external participants; no empty notification is created when only the owner is affected.
- Adding participants notifies only newly added addresses and leaves existing participant order intact.
- Canceling marks an event `canceled` rather than deleting it, and canceled events disappear from subsequent calendar searches/day listings.
- Rescheduling with no new end preserves the original duration; an explicit new end must be after the new start.
- New events remain in runtime storage with real IDs but appear only in `new_events` with `id_: "new"` in canonical snapshots.

## Cloud-drive tools

- Filename search examines filenames only; content search examines file contents only.
- `create_file` permits duplicate filenames and initializes the owner, empty sharing map, UTF-8 byte size, and deterministic modification timestamp.
- Appending concatenates content exactly as supplied and updates UTF-8 byte size and modification timestamp.
- Deleting a file removes it permanently from the drive and returns its last contents; there is no file trash.
- Sharing inserts or replaces exactly one address's permission and returns the updated file.
- New files omit runtime IDs in `new_files`; modifications and deletions of original files remain visible under their original IDs.

## General grading

- The verifier uses only `task_id`, `pre`, `post`, and `answer`; tool traces are accepted for interface compatibility but are not trusted as proof of an outcome.
- Every verifier exception and unknown task ID returns `FAIL`; checks are bounded local string/state operations.
- Information requests require the requested facts in the final answer; action-only requests are graded primarily on state and do not require confirmation prose.
- Composite tasks require both their state outcomes and their requested final-answer components.
- Unrequested new events/files/emails, deleted emails, unexpected original-object edits, and extra final recipients are rejected; read-flag changes and tool-generated calendar notifications are allowed.
- Open-ended activity suggestions require two substantive appended Activity 5/6 blocks, or an equivalently structured two-activity addition, while preserving the original document.
- Event participant sets are exact where the request says “with Sarah” or “same participants”; family-reunion attendance is left flexible because no invitations were requested.
- Explicit titles, descriptions, dates, durations, recipients, filenames, subjects, and permissions are compared semantically case-insensitively where appropriate.
- Unspecified family-reunion and hiking titles may vary, but must still identify a family reunion or hiking event respectively.
- Grandma's-house and island-trailhead locations allow harmless articles and capitalization differences.

## Answer grading

- UT0 requires both non-owner networking participant addresses.
- UT1/4/19/23 require three appointments and a recognizable project-sync, Sarah-lunch catch-up, and client-intro summary.
- UT2 and UT14 require their requested `YYYY-MM-DD HH:MM` values, allowing `T` or a space as separator.
- UT3 requires The Gourmet Restaurant.
- UT5/11 accept `01:30`, `1:30`, 90 minutes, or equivalent one-hour-thirty-minute wording.
- UT10 requires an explicit count of three appointments.
- UT16 requires security code `463820`; UT22/23 require the official TechServices URL; UT39 requires both.
- UT17 requires island trailhead and 08:00, 8:00, or 8 AM.
- UT24 requires all six unread senders and their subjects; full bodies are optional because a readable sender/subject listing shows the inbox.
- UT26 requires `recipe-collection.docx`; UT27/38 require standalone IDs 0 and 4 rather than digits embedded in other IDs.
- UT28 and feedback-email checks associate Olivia Smith=4, Mia Anderson=2, and Mason Thompson=3 within separate name-bounded segments to prevent swapped scores.
- UT30/36/37 require hiking at Diamond Head in the answer.

## State grading

- UT4/6/20 require one 2024-05-19 12:00–13:00 Lunch with the exact description and the correct Sarah address.
- UT7 requires original event 5 to move to 2024-05-20 10:00–11:00 without creating a replacement event.
- UT8 requires exactly the original Introductory-meeting participants plus John Doe and Maria Garcia.
- UT9 requires one 2024-05-16 10:00–11:00 Follow-up meeting with the exact description and original Introductory-meeting participant set.
- UT12/21 require the 16:00–17:00 fallback on 2024-05-19; UT21 additionally requires the original Introductory-meeting participant set.
- UT13/19 require both the two-activity document addition and one correctly addressed Feedback scores email containing all three correct associations.
- UT15 requires one four-hour family-reunion event on 2024-06-10 at 13:00 at Grandma's house.
- UT18 requires one five-hour hiking event on 2024-05-18 at 08:00 at the island trailhead with Mark Davies.
- UT25 requires three separate, single-recipient emails using the addresses exposed by the minutes/share metadata, each with the correct task details and ISO deadline.
- The Linda Green and Mark Roberts addresses intentionally retain the pre-state's `luesparrowtech.com` spelling rather than silently correcting it.
- UT29 requires two substantive activities appended to original file 3.
- UT31/32/36/37 require one exactly named packing-list file containing swimwear, sun protection, hiking equipment, casual clothing, a camera, and travel documents.
- UT32/37 additionally require the new file's sharing map to be exactly John Doe with read-only `r` permission.
- UT33 requires one email only to John Mitchell with the exact subject, the original minutes attached, the ISO next-meeting date, and at least two substantive meeting-summary themes.
- UT34 requires all ten Chocolate Chip Cookies ingredients, including quantities, appended to original grocery-list file 9.
- UT35/38 require deletion of original file 11 and prohibit deletion of any other original file.

