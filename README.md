# Almanac

A Markdown structure for software projects that lets a developer or a coding agent pick up unfinished work without reading the conversation that started it.

## See it first

This example uses the `delivery` part. A teammate stopped halfway through a review. [Open their progress record](examples/invoice-import/1-paused-in-review/Sprints/v1.2.0/ACME-412-InvoiceImport/PROGRESS.md) and see whether you can tell what was approved, what is still wrong, which revision needs review and why customers do not have the feature yet. The [worked example](examples/invoice-import/README.md) has the questions and answers.

## Set it up by talking to your agent

Open your coding agent in your project and tell it:

```text
Set up Almanac for this project. Clone https://github.com/nshah-tech/Almanac into a temporary folder and follow its AGENTS.md.
```

It looks at your project, asks a few questions, and shows you what it would set up and why. It builds that after you say yes. The [setup skill](.agents/skills/almanac-setup/SKILL.md) is plain Markdown, so any agent that can read files and run a command can follow it.

The clone is only needed during setup. If you already have a copy, name its folder instead of the link. You can also [set it up yourself](#set-it-up-yourself).

## What you can get

Take only the parts you need, and add others later. [Choosing parts](docs/PARTS.md) says when each one is worth it.

| Part | What it gives you |
| --- | --- |
| `topics` | One page per idea or task, and a dashboard with the next step for each |
| `delivery` | Proposals, and progress records that tie every review and check to a revision, so an approval for old code is not mistaken for an approval of new code |
| `handbook` | What the product is, the rules it must keep and how to run it |
| `wiki` | What customers have today, kept apart from plans and history |
| `decisions` | Lasting choices and the reasons for them |
| `operations` | Incidents, runbooks and known kinds of failure |
| `skills` | Seven instructions for agents, from planning to release |
| `checks` | A doctor that finds contradictions, such as work marked as released with a review still open |

Every setup includes one permission table that says what an agent may do and what needs a yes. Merging, deploying, deleting and writing to a tracker always need one.

You need Git, Python 3.9 or later and a text editor. There is no account, service or tracker to set up, and nothing here uses the network.

## Set it up yourself

Clone this repository next to your projects, then run the setup.

```bash
git clone https://github.com/nshah-tech/Almanac almanac
python3 almanac/almanac.py init my-project --name "My project" --description "What it does" --parts lite
```

`lite` is just topics and `full` is everything. You can also list parts, as in `--parts topics,wiki`. Leave out `--name` to be asked instead. Then open the new `README.md`, which links to what you chose.

### In a repository that already has files

Use the same command. It shows what it would do and changes nothing. Your own `README.md` and similar files stay as they are. If a file such as `AGENTS.md` exists in both places, you choose which one to keep. The preview ends with the command that applies exactly that plan.

### With several repositories

Give Almanac its own repository and name the others.

```bash
python3 almanac/almanac.py init team-docs --name "Acme" --parts full --repo api=../api --repo ui=../ui
```

Relative paths are shared with your team. Absolute paths go into `almanac.local.json`, which Git ignores. See [working across repositories](docs/MULTI-REPO.md).

## Keep it current

Tell your agent:

```text
Upgrade Almanac in this project. Clone https://github.com/nshah-tech/Almanac into a temporary folder and follow its AGENTS.md.
```

To add a part, say which one, or describe what you are missing. To do it yourself, get the newer Almanac and run its `upgrade` command on your project. Files you never edited are updated, files you did edit are your decision, and files that belong to your project are not touched. The same command adds parts with `--add`. See [upgrading](docs/UPGRADING.md).

## What it does not do

Almanac does not run your agents, deploy your code, talk to a tracker or enforce permissions. The permission table is an instruction that agents read. For limits that must hold, use your Git host's branch protection and your agent's own settings.

Ideas for later are in [the roadmap](docs/ROADMAP.md).

## License

[MIT](LICENSE). A copy of the licence goes into `.almanac/` in your project, for the Almanac files only. It says nothing about how you license your own work.
