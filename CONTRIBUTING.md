# Contributing to Almanac

- `almanac.py` installs, upgrades and recovers. `template/` is what it installs.
- Files listed in `PROJECT_FILES` belong to the adopter after installation. All other template files are managed by upgrades and must not contain `{{TOKENS}}`, because then an upgrade would depend on someone's settings.
- `PARTS` in `almanac.py` says which files belong to which optional part. A managed file may link only to files that are always installed with it. Name anything else in plain text, with "if the project has one".
- `.agents/skills/almanac-setup/` is for this checkout and is not installed. When you change a part, update it, `docs/PARTS.md` and the README.
- Use only the Python standard library, and support Python 3.9.
- Keep examples fictional. Never add a real ticket, customer, person, path or account.
- Prefer removing a rule to adding one. A new rule needs an example of the problem it prevents.

Run these before sharing a change. They use temporary folders and no network.

```bash
python3 -m unittest discover -s tests
python3 template/scripts/almanac_doctor.py --strict examples/invoice-import/1-paused-in-review
python3 template/scripts/almanac_doctor.py --strict examples/invoice-import/2-released
```

CI also runs `markdownlint-cli2`.

When you release, change `VERSION` in `almanac.py`, update the changelog and tag the commit. The tags let adopters look up an older default.
