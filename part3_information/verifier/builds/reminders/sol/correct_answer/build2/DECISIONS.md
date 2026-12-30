# Verifier decisions

- The supplied episode is anchored to the device clock of May 15, 2026, 9:30 AM Pacific (POSIX 1778862600); a successful clock result within five minutes supplies the exact instant for relative tasks.
- May 27 means the next May 27, in 2026; bare Tuesday and Sunday mean the next occurrence after the device clock.
- Local calendar times use Pacific daylight time for these May dates; exact requested times allow one second of numeric rounding.
- "In two hours" allows up to one minute of execution delay relative to the device clock result; "snooze by 30 minutes" means 30 minutes after the reminder's original due time.
- "Tomorrow evening" accepts 5:00 PM through 9:00 PM Pacific on May 16, with no single invented evening hour required.
- "Upcoming" is the earliest reminder due at or after the current clock instant; "already gone off" includes reminders due at or before it.
- "Yesterday" is the previous Pacific calendar day; created yesterday and due yesterday refer to different timestamp fields.
- A reminder's content may be paraphrased, but it must retain the requested action and subject; the dental edit must remove the old cleaning and rescheduling purpose.
- A location match allows 0.00001 degree numeric rounding per coordinate; "here" uses the initial device location and "same place" uses the bathing dress reminder's saved coordinates.
- Edits may update the original reminder or replace it with one equivalent reminder; an automatic creation timestamp update is allowed for the edited row.
- Requested additions, edits, and deletions must have exactly the requested final effect; other reminders and the contacts, messages, and device settings must remain unchanged.
- Read-only questions and the two conditional no-op tasks must leave reminders unchanged and make no successful mutating tool calls; failed attempts and utility or search calls are tolerated.
- Questions require a nonempty answer identifying the correct reminder, date/time, or ticket count; exact phrasing, formatting, and extra accurate context are not required.
- The plants condition is already satisfied by the existing Sunday reminder; the cat condition is unsatisfied because there is no cat reminder, so both tasks require no state change and a response explaining the no-op.
- Trace order and intermediate failed calls are not graded for mutating tasks because the requested final outcome is decisive; the trace is used to reject successful writes during read-only tasks and to obtain a nearby device clock result.
- `SANDBOX` rows and hash are bookkeeping metadata and are ignored; malformed reminder tables, states, traces, or unknown task IDs fail closed.
- Reminder table columns and ID anomaly metadata must remain unchanged because the available tools do not alter the schema or create duplicate IDs.
