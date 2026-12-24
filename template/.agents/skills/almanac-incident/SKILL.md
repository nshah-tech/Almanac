---
name: almanac-incident
description: Write up a production incident after service is restored. Use for "write an incident report", "post-mortem" or "what went wrong with".
---

# Write up an incident

This uses the `Operations/` folder. If the project does not have one, ask where the report should go.
Restore service first. This comes after.

1. Collect the times, messages and changes involved. Mark guesses as guesses.
2. Copy `Operations/Incidents/_template.md` to `Operations/Incidents/YYYY-MM-DD-short-title.md` and fill it in.
3. Keep asking why until the cause is something about the system that can be changed. Do not name a person as the cause.
4. Give each follow-up an owner and a date. Ask before creating tickets.
5. If this kind of failure is new, add a row to `Operations/KNOWN-FAILURE-MODES.md` with what will catch it next time. If it is not new, add this case to the existing row and explain why the guard did not work.

Leave out customer names, personal data and secrets.
