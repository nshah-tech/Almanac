# Changelog

Versions follow [semantic versioning](https://semver.org/). A major version means you have to change something by hand, a minor version adds things and a patch fixes them.

## 1.0.0 (2026-12-24)

The first public version.

- A setup skill that lets an agent ask what you need, show a setup and build it once you agree
- Eight optional parts, from a single page per topic to full delivery records. Add more at any time with `upgrade --add`
- Progress records that tie every review and check to a revision, with separate statuses for Merged, Verified and Released
- A Wiki for released behavior, kept apart from plans and history
- One permission table for agents. Merging, deploying, deleting and tracker writes always need a yes
- `init`, `upgrade` and `recover`, with a preview, a plan you approve and automatic rollback
- A read-only doctor that finds contradictions, broken links and private paths
- Seven optional skills for delivery and a worked handoff example
