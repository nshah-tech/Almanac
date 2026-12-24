# Working across repositories

Give Almanac its own repository. Code stays where it is, and one progress record covers the whole outcome. Progress records come with the `delivery` part.

## Set up each machine

The shared config lists repositories by name.

```json
"repos": [
  { "name": "api", "purpose": "Invoices and imports", "path": "../api" },
  { "name": "ui", "purpose": "The web app" }
]
```

A relative path works for everyone who keeps the repositories side by side. If yours are somewhere else, say so in `almanac.local.json`, which Git ignores.

```json
{ "repos": { "ui": "/work/acme-web" } }
```

A local path wins over a shared one. The local file can only say where things are. It cannot grant permissions.

## Who does what

One person or agent can hold more than one role. For risky work, the reviewer is not the builder.

### Coordinator

1. Write one progress record with a row for each change, and the order in which they merge.
2. Give each checkout to one builder.
3. Pass findings to the builder who owns the change.
4. After the merges, run a check on the merged revisions together. Record it as `Combined`, with all the revisions.

### Builder

1. Work only in your own checkout.
2. Report your target branch, current head and evidence to the coordinator.
3. Fix findings, and leave them open for the reviewer to close.

### Reviewer

1. Record the base and head that you compared.
2. Read the companion changes too, at the revisions they have now.
3. Report findings and leave the code alone.

Only the coordinator edits `PROGRESS.md`. Everyone else sends updates, so two people never overwrite each other.

## What to give a builder or reviewer

Send this, and they will not need your conversation.

```text
Work item:   ACME-412, proposal revision 2, approved by Priya on 2026-04-09
Your part:   review ui #18
Compare:     base U0, head U2
Companion:   api #41, merged as M1
Look at:     finding R1, then the difference between U1 and U2
Do not:      edit code, push or merge
Return:      findings with IDs, what you checked and what you could not check
```

## When things move

| Event | What the coordinator does |
| --- | --- |
| A builder pushes after a review | Set that change to `Recheck required` |
| One change merges and another is rejected | Keep the status, and write down whether the merged one is safe on its own |
| `api` changes after the combined check | Run the combined check again, even though `ui` did not move |
| A release branch gets an urgent fix | Add the back-merge to "Before closing" |
