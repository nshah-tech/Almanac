# Choosing parts

Take what helps today. Any part can be added later, and nothing breaks when one is missing.

| Part | What it adds | Take it when |
| --- | --- | --- |
| `topics` | `Topics/`, one page per idea or task and a dashboard | You keep losing track of what was decided and what comes next |
| `delivery` | `Sprints/`, `WORKFLOW.md`, `TODO.md` | Changes are reviewed and released, or someone else may have to finish them |
| `handbook` | `PROJECT.md`, `SETUP.md` | You explain the product, its rules or its setup more than once |
| `wiki` | `Wiki/`, what released features do today | People ask what the product does, and the plans no longer match |
| `decisions` | `Decisions/`, one page per lasting choice | Old choices get argued again because nobody wrote down why |
| `operations` | `Operations/`, incidents and runbooks | Something runs in production and can break |
| `skills` | `.agents/skills/`, seven instructions for agents. Needs `delivery` | Agents do some of the planning, building or reviewing |
| `checks` | `scripts/almanac_doctor.py` and a GitHub workflow | Several people edit the files, or you want contradictions found for you |

Every project needs `topics`, `delivery` or both. `lite` is short for `topics`, and `full` is short for all of them.

Every setup also gets `README.md`, `AGENTS.md`, `CLAUDE.md`, the settings in `almanac.config.json`, a few lines in `.gitignore` and a small `.almanac/` folder that records the version.

## Topics or delivery

A topic is one page with a goal, where it stands and a log. It suits ideas, research, writing and small tools.

Delivery has a proposal that someone approves, and a progress record that ties each review and check to an exact revision. It suits work where "is this approved?" and "do customers have it?" need a certain answer.

With both, let an idea start as a topic. When it is time to build it, write a proposal and link to it from the topic.

## Three setups

**Someone contributing to an open source project.** They have many ideas, a few pull requests and no releases of their own.

```bash
python3 almanac.py init ../contributions --name "Contributions" --parts lite --repo app=../app
```

**One person with a small product.** People use it, and an agent does much of the building.

```bash
python3 almanac.py init ../shop --name "Shop" --parts topics,delivery,handbook,wiki,skills --allow commit
```

**A team with several repositories.** Work passes between people, and production has to stay up.

```bash
python3 almanac.py init ../team-docs --name "Acme" --parts full --repo api=../api --repo ui=../ui
```

## Changing your mind

```bash
python3 almanac.py upgrade ../shop --add decisions,operations
```

This shows a preview first. Files you already have are not replaced without your decision. To stop using a part, delete its files. Upgrades leave them deleted.
