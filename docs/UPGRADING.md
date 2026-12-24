# Upgrading

Always run `almanac.py` from the version you are moving **to**. Your project never upgrades itself, so an old script cannot damage newer files.

Commit your work first. You can then review the result with `git diff`.

## Upgrade a project

```bash
python3 almanac/almanac.py upgrade my-project
```

This is a preview and changes nothing. It sorts files into these groups.

| File | What happens |
| --- | --- |
| Belongs to your project, such as `PROJECT.md`, your Wiki pages and your sprints | Never touched |
| Managed by Almanac, and you did not edit it | Updated |
| Managed by Almanac, you edited it, and there is no new version | Left alone |
| Managed by Almanac, you edited it, and there is a new version | You decide |
| You deleted it | Stays deleted |
| Belongs to a part you did not choose | Not installed |
| No longer part of Almanac | Reported, never deleted |

For each file that needs a decision, compare yours with the same path under `template/`. Then do one of these.

- **Keep yours** with `--keep FILE`.
- **Take the new one** with `--take FILE`. Yours has to be committed first, so that you can get it back.
- **Combine them.** Edit your file, then use `--keep FILE`.

Write `all` instead of a file name to choose the same for every file that is still undecided.

To see only what changed in Almanac since the version you have, compare the two release tags in the Almanac checkout. Your installed version is in `.almanac/lock.json`.

When every decision is made, the preview prints a command that ends in `--apply` and a plan ID. That command applies exactly what you saw. If a file changes in the meantime, it stops and changes nothing. Running the same upgrade again reports that everything is up to date.

## Add a part

```bash
python3 almanac/almanac.py upgrade my-project --add wiki,decisions
```

This works like any other upgrade, with the same preview. Your `README.md` belongs to you, so the preview lists the rows you may want to add to it. [Choosing parts](PARTS.md) describes them all.

## If something goes wrong

A failed run puts every file back by itself. If the computer stopped halfway, run this.

```bash
python3 almanac/almanac.py recover my-project
```

It restores all the files from before the run. If you edited one of them after the interruption, it changes nothing, tells you which file it was and leaves the saved copies in `.almanac-recovery/old`.
