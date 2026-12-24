# Ideas for later

Nothing here is promised or built. An idea moves out of this page when someone has needed it in a real project.

## Skills and workflows made for one project

Setup could notice what someone does again and again, and offer to write a skill or a workflow for it. Examples are a release checklist, how to answer a support request, or how to prepare a pull request for a particular project.

Questions to answer first:

- How does it learn what repeats? Asking is simple. Reading the project's history finds more, but may surface private things.
- Who checks a generated skill before an agent follows it? It should be shown and approved like any other change.
- How does it stay correct when the project changes?
- Such a skill has to stay inside the permission table. It must never become a way to grant something.

What already works today: write your own skill in `.agents/skills/` with a name that does not start with `almanac-`. Upgrades never touch it.
