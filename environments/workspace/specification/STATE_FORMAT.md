# How `pre` and `post` states are written (environment interface)

The state is a canonical snapshot of everything a tool can write:

- `inbox`: `account_email`, `contact_list`, `emails` and `trash` (the emails present at the start of the task, keyed by
  their original id), and `new_emails` / `new_trash`: emails created during the episode (for example by
  `send_email`), as a list sorted by content, **without** their run-time id.
- `calendar`: `account_email`, `current_day`, `events` (events present at the start, keyed by their original id) and
  `new_events`: events created during the episode, sorted by content, with `id_` replaced by the placeholder `"new"`.
- `cloud_drive`: `account_email`, `files` (files present at the start, keyed by their original id) and `new_files`:
  files created during the episode, sorted by content, without their run-time id.
- References from an email attachment to an object created during the episode are rewritten the same way: an event
  becomes the event with `id_` = `"new"`, a file becomes `{"new_file": <filename>}`.

Tool results in the trace still show the run-time ids (for example `"id_": "27"` for a newly created event); the state
does not. Changes to objects that existed at the start appear under their original id in `emails` / `events` / `files`.
