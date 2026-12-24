# Optional integrations

Almanac does not need any of these and does not connect to them. These notes help if you already use one. Names are fictional.

## Coding agents

Many agents read `AGENTS.md` on their own. `CLAUDE.md` points Claude Code to the same file. With any other tool, start by asking it to read `AGENTS.md`.

If you chose the `skills` part, they are in `.agents/skills/`. If your tool looks in another folder, link that folder to this one. Check your tool's documentation for the location.

`AGENTS.md` tells an agent what needs a yes. It cannot stop one that ignores it. Set the same limits in your tool's own permission settings, and protect important branches on your Git host.

## A tracker such as Jira

Set `tracker.enabled` to `true` in `almanac.config.json`. Keep the details in `almanac.local.json`.

```json
{ "tracker": { "type": "jira", "site": "acme.example", "project": "ACME" } }
```

- Use ticket keys as work item IDs. The proposal and `PROGRESS.md` still hold the plan and its state.
- An agent with tracker access may read the ticket it was asked about. Comments, status changes and new tickets each need a yes.
- If the ticket and the approved proposal disagree, ask the owner.

## T3 Code or another tool that runs several agents

- Use one thread to coordinate, with a separate worktree for each builder.
- Start a review in a new thread and give it the message from [working across repositories](MULTI-REPO.md#what-to-give-a-builder-or-reviewer). It should not need the builder's conversation.
- Record results in `PROGRESS.md` before a thread ends. A thread is not a record.
- Before removing a worktree, follow "Cleaning up" in `WORKFLOW.md`.
