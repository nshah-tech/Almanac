#!/usr/bin/env python3
"""Check an Almanac project. Reads files, writes nothing, uses no network.

    python3 scripts/almanac_doctor.py            check this project
    python3 scripts/almanac_doctor.py PATH       check the project at PATH
    python3 scripts/almanac_doctor.py --strict   treat warnings as errors

Exit code 0 means no errors. Private values from almanac.local.json and
absolute paths are never printed, so the output is safe to share or log.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
import urllib.parse

CONFIG = "almanac.config.json"
LOCAL = "almanac.local.json"
LOCK = ".almanac/lock.json"
RECOVERY = ".almanac-recovery"

# --- shared configuration ----------------------------------------------------

DEFAULT_PERMISSIONS = {
    "editFiles": "allowed",
    "createBranch": "ask",
    "commit": "ask",
    "push": "ask",
    "openPullRequest": "ask",
    "trackerWrite": "ask",
    "merge": "ask",
    "deploy": "ask",
    "deleteOrCleanUp": "ask",
}
# These affect other people or cannot be undone, so no setting can pre-approve them.
ALWAYS_ASK = ("trackerWrite", "merge", "deploy", "deleteOrCleanUp")

CONFIG_KEYS = {"project", "workItemPrefix", "tracker", "repos", "release", "permissions", "rules"}
LOCAL_KEYS = {"repos", "tracker", "notes"}
REPO_KEYS = {"name", "purpose", "path", "stack", "runtime", "packageManager"}

HOME_PATH = re.compile(r"(?<![\w.])(?:/home/|/Users/|[A-Za-z]:\\Users\\)[^\s/\\`'\"<>|)]+")


def is_machine_path(value: str) -> bool:
    """True for a path that only makes sense on one machine."""
    return (
        value.startswith(("~", "file:"))
        or pathlib.PurePosixPath(value).is_absolute()
        or pathlib.PureWindowsPath(value).is_absolute()
    )


def _strings(value, where=""):
    if isinstance(value, str):
        yield where, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(item, f"{where}.{key}" if where else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from _strings(item, f"{where}[{index}]")


def check_config(config) -> list[str]:
    """Problems in the shared config. Names fields, never echoes their values."""
    if not isinstance(config, dict):
        return [f"{CONFIG} must contain a JSON object"]
    problems = []

    for key in sorted(set(config) - CONFIG_KEYS):
        problems.append(f"{CONFIG}: unknown setting '{key}'")

    project = config.get("project")
    if not isinstance(project, dict) or not str(project.get("name") or "").strip():
        problems.append(f"{CONFIG}: project.name is required")

    tracker = config.get("tracker", {})
    if not isinstance(tracker, dict):
        problems.append(f"{CONFIG}: tracker must be an object")
    else:
        if not isinstance(tracker.get("enabled", False), bool):
            problems.append(f"{CONFIG}: tracker.enabled must be true or false")
        for key in sorted(set(tracker) - {"enabled"}):
            problems.append(f"{CONFIG}: move tracker.{key} to {LOCAL}, tracker details are private")

    repos = config.get("repos", [])
    if not isinstance(repos, list):
        problems.append(f"{CONFIG}: repos must be a list")
        repos = []
    names = set()
    for index, repo in enumerate(repos):
        if not isinstance(repo, dict) or not str(repo.get("name") or "").strip():
            problems.append(f"{CONFIG}: repos[{index}] needs a name")
            continue
        if repo["name"] in names:
            problems.append(f"{CONFIG}: repos[{index}] repeats a name used earlier")
        names.add(repo["name"])
        for key in sorted(set(repo) - REPO_KEYS):
            problems.append(f"{CONFIG}: repos[{index}] has unknown setting '{key}'")

    permissions = config.get("permissions", {})
    if not isinstance(permissions, dict):
        problems.append(f"{CONFIG}: permissions must be an object")
    else:
        for key, value in permissions.items():
            if key not in DEFAULT_PERMISSIONS:
                problems.append(f"{CONFIG}: unknown permission '{key}'")
            elif value not in ("ask", "allowed"):
                problems.append(f"{CONFIG}: permissions.{key} must be 'ask' or 'allowed'")
            elif key in ALWAYS_ASK and value != "ask":
                problems.append(f"{CONFIG}: permissions.{key} must stay 'ask'")

    for where, value in _strings(config):
        if HOME_PATH.search(value) or (where.endswith(".path") and is_machine_path(value)):
            problems.append(f"{CONFIG}: {where} holds a path from one machine, move it to {LOCAL}")
    return problems


def check_local(local, repo_names) -> list[str]:
    if not isinstance(local, dict):
        return [f"{LOCAL} must contain a JSON object"]
    problems = []
    for key in sorted(set(local) - LOCAL_KEYS):
        if key == "permissions":
            problems.append(f"{LOCAL}: permissions belong in {CONFIG}, a local file cannot grant them")
        else:
            problems.append(f"{LOCAL}: unknown setting '{key}'")
    repos = local.get("repos", {})
    if not isinstance(repos, dict):
        problems.append(f"{LOCAL}: repos must map a repository name to a path")
    elif set(repos) - set(repo_names):
        problems.append(f"{LOCAL}: repos has a name that is missing from {CONFIG}")
    return problems


# --- Markdown helpers ----------------------------------------------------------

LINK = re.compile(r"\[[^\]]*\]\(\s*<?([^)>\s]+)>?(?:\s+\"[^\"]*\")?\s*\)")
COMMENT = re.compile(r"<!--.*?-->", re.S)
CODE = re.compile(r"`[^`\n]*`")
SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def without_fences(text: str) -> str:
    """Blank out fenced code, keeping line numbers intact."""
    lines, fence = [], None
    for line in text.splitlines():
        stripped = line.lstrip()
        mark = stripped[:3]
        if fence is None and mark in ("```", "~~~"):
            fence = mark
            lines.append("")
        elif fence is not None:
            if mark == fence:
                fence = None
            lines.append("")
        else:
            lines.append(line)
    return "\n".join(lines)


def without_comments(text: str) -> str:
    return COMMENT.sub(lambda match: "\n" * match.group().count("\n"), text)


def links(text: str):
    """Local link targets with their line numbers."""
    body = without_comments(without_fences(text))
    for number, line in enumerate(body.splitlines(), 1):
        for target in LINK.findall(CODE.sub("", line)):
            if SCHEME.match(target) or target.startswith("#"):
                continue
            yield number, urllib.parse.unquote(target.split("#", 1)[0])


def section(text: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}[ \t]*$", text, re.M | re.I)
    if not match:
        return ""
    rest = text[match.end():]
    end = re.search(r"^## ", rest, re.M)
    return rest[: end.start()] if end else rest


def table(text: str, heading: str) -> list[dict]:
    """Rows of the first table under a heading, keyed by lower-case column name."""
    rows, columns = [], None
    for line in section(text, heading).splitlines():
        line = line.strip()
        if not line.startswith("|"):
            if columns:
                break
            continue
        cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line)[1:-1]]
        if columns is None:
            columns = [c.lower() for c in cells]
        elif not all(re.fullmatch(r":?-+:?", c) for c in cells):
            rows.append(dict(zip(columns, cells + [""] * (len(columns) - len(cells)))))
    return rows


def value(cell: str | None) -> str:
    """A table cell without code marks. '-' and an empty cell both mean 'nothing yet'."""
    cleaned = (cell or "").replace("`", "").strip()
    return "" if cleaned in ("-", "–", "—") else cleaned


# --- progress records ----------------------------------------------------------

PROGRESS_MARK = "<!-- almanac-progress: 1 -->"
STATUSES = ("Planning", "Approved", "Building", "In review", "Blocked",
            "Merged", "Verified", "Released", "Closed", "Withdrawn")
CHANGE_STATES = ("Building", "In review", "Recheck required", "Approved", "Merged")
RESULTS = ("passed", "failed", "blocked", "not run")
ENVIRONMENTS = ("local", "ci", "staging", "production")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def fields(text: str) -> dict:
    head = text.split("\n## ", 1)[0]
    return {k.lower(): v.strip() for k, v in re.findall(r"^- \*\*([^*]+)\*\*:(.*)$", head, re.M)}


def check_progress(text: str) -> list[str]:
    """Contradictions inside one progress record."""
    text = without_comments(without_fences(text.replace(PROGRESS_MARK, "")))
    problems = []
    info = fields(text)
    status = info.get("status", "")

    if status not in STATUSES:
        problems.append("Status must be one of: " + ", ".join(STATUSES))
    for name in ("Owner", "Next action"):
        if not value(info.get(name.lower())):
            problems.append(f"{name} is missing")
    if not DATE.fullmatch(info.get("updated", "")):
        problems.append("Updated must be a date such as 2026-04-16")
    if info.get("risk") not in ("Low", "Medium", "High"):
        problems.append("Risk must be Low, Medium or High")
    if status not in ("Planning", "Blocked", "Withdrawn"):
        approved = value(info.get("approved"))
        if not approved or approved.lower().startswith("not yet"):
            problems.append(f"Status is {status} but no approval is recorded")

    # Changes: a review only counts for the revision it looked at.
    merged, unfinished = [], []
    for row in table(text, "Changes"):
        name = value(row.get("change")) or "a change"
        state = value(row.get("state"))
        reviewed, current = value(row.get("reviewed head")), value(row.get("current head"))
        merged_as = value(row.get("merged as"))
        if state.startswith("Withdrawn"):
            if not state.partition(":")[2].strip():
                problems.append(f"{name}: give a reason, for example 'Withdrawn: replaced by #20'")
            continue
        if state not in CHANGE_STATES:
            problems.append(f"{name}: State must be one of {', '.join(CHANGE_STATES)} or 'Withdrawn: reason'")
        if not value(row.get("target")):
            problems.append(f"{name}: Target is missing")
        if state in ("Approved", "Merged"):
            if not reviewed or not value(row.get("reviewed base")):
                problems.append(f"{name}: {state} without a reviewed base and head")
            elif reviewed != current:
                problems.append(f"{name}: {state}, but the reviewed head is not the current head")
        if state == "In review" and reviewed and reviewed != current:
            problems.append(f"{name}: the head moved after review, State should be 'Recheck required'")
        if state == "Merged":
            if not merged_as:
                problems.append(f"{name}: Merged without the merged revision")
            merged.append((name, merged_as))
        else:
            unfinished.append(name)

    open_findings = []
    for row in table(text, "Findings"):
        name = value(row.get("id")) or "a finding"
        state = value(row.get("state"))
        if state not in ("Open", "Closed", "Accepted"):
            problems.append(f"{name}: finding State must be Open, Closed or Accepted")
        if state == "Open":
            open_findings.append(name)

    # Evidence is append-only. The newest row for a check decides its result.
    latest = {}
    for row in table(text, "Evidence"):
        name = value(row.get("check")) or "a check"
        result = value(row.get("result")).lower()
        environment = value(row.get("environment")).lower()
        if result not in RESULTS:
            problems.append(f"{name}: Result must be one of {', '.join(RESULTS)}")
        if environment not in ENVIRONMENTS:
            problems.append(f"{name}: Environment must be local, CI, staging or production")
        if name.lower().split()[0] == "ci" and environment != "ci":
            problems.append(f"{name}: a {environment or 'missing'} result cannot stand in for CI")
        if result in ("passed", "failed"):
            for column in ("revision", "evidence"):
                if not value(row.get(column)):
                    problems.append(f"{name}: {result} without {column}")
            if not DATE.fullmatch(value(row.get("date"))):
                problems.append(f"{name}: {result} without a date")
        latest[name.lower()] = (name, result, environment, value(row.get("revision")))

    done = ("Merged", "Verified", "Released", "Closed")
    if status in done:
        for name in unfinished:
            problems.append(f"Status is {status} but {name} is not merged or withdrawn")
        for name in open_findings:
            problems.append(f"Status is {status} but finding {name} is open")
        if len(merged) > 1:
            combined = [r for key, r in latest.items() if key.startswith("combined") and r[1] == "passed"]
            if not any(all(rev in r[3] for _, rev in merged) for r in combined):
                problems.append("Several changes merged, but no passed 'Combined' check names every merged revision")

    shipped = bool(merged)
    if status in ("Merged", "Verified", "Released") and not shipped:
        problems.append(f"Status is {status} but nothing is recorded as merged")
    if status in done[1:] and shipped:
        for name, result, environment, _ in latest.values():
            if status == "Verified" and environment == "production":
                continue  # comes with the release
            if result != "passed":
                problems.append(f"Status is {status} but the latest result for '{name}' is {result or 'missing'}")
        seen = {environment for _, result, environment, _ in latest.values() if result == "passed"}
        if not seen:
            problems.append(f"Status is {status} without any passed evidence")
        elif info.get("risk") == "High" and "staging" not in seen:
            problems.append(f"Status is {status} and risk is High, but no staging check passed")
        if status in ("Released", "Closed") and "production" not in seen:
            problems.append(f"Status is {status} but no production check shows it is available")
    if status == "Closed" and re.search(r"^\s*- \[ \]", section(text, "Before closing"), re.M):
        problems.append("Status is Closed but 'Before closing' still has open items")
    return problems


# --- project checks -------------------------------------------------------------

DOC_FILES = ("AGENTS.md", "CLAUDE.md", "WORKFLOW.md", "README.md", "PROJECT.md", "SETUP.md", "TODO.md")
DOC_FOLDERS = ("Topics", "Sprints", "Wiki", "Decisions", "Operations", ".agents")


class Report:
    def __init__(self):
        self.errors, self.warnings, self.notes = [], [], []


def load_json(path: pathlib.Path):
    """Return (data, problem). The problem gives a position, never file content."""
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except json.JSONDecodeError as error:
        return None, f"{path.name} is not valid JSON (line {error.lineno}, column {error.colno})"
    except (OSError, UnicodeDecodeError):
        return None, f"{path.name} cannot be read as UTF-8 text"


def git(root: pathlib.Path, *args: str):
    """Exit code of a read-only git command, or None if git cannot answer."""
    try:
        inside = subprocess.run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"],
                                capture_output=True, check=False)
        if inside.returncode != 0:
            return None
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False).returncode
    except OSError:
        return None


def documents(root: pathlib.Path):
    for name in DOC_FILES:
        if (root / name).is_file():
            yield root / name
    for folder in DOC_FOLDERS:
        if (root / folder).is_dir():
            yield from sorted(p for p in (root / folder).rglob("*.md") if p.is_file())


def check_project(root: pathlib.Path) -> Report:
    report = Report()
    root = root.resolve()

    if (root / RECOVERY).exists():
        report.errors.append("an interrupted install or upgrade needs recovery, "
                             "run 'almanac.py recover' from your Almanac checkout")

    # Configuration
    names = []
    if not (root / CONFIG).is_file():
        report.errors.append(f"{CONFIG} is missing")
    else:
        config, problem = load_json(root / CONFIG)
        if problem:
            report.errors.append(problem)
        else:
            report.errors.extend(check_config(config))
            if isinstance(config, dict) and isinstance(config.get("repos", []), list):
                names = [r["name"] for r in config.get("repos", []) if isinstance(r, dict) and r.get("name")]

    if (root / LOCAL).exists():
        local, problem = load_json(root / LOCAL)
        report.errors.extend([problem] if problem else check_local(local, names))
        if git(root, "ls-files", "--error-unmatch", "--", LOCAL) == 0:
            report.errors.append(f"{LOCAL} is tracked by Git and would be shared, remove it from the index")
        elif git(root, "check-ignore", "-q", "--", LOCAL) == 1:
            report.errors.append(f"{LOCAL} is not ignored by Git, add it to .gitignore before committing")

    # Documents
    unmarked = 0
    released = {}
    texts = {}
    for path in documents(root):
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            report.warnings.append(f"{rel}: cannot be read as UTF-8 text")
            continue
        texts[rel] = (path, text)

        for number, target in links(text):
            place = root / target.lstrip("/") if target.startswith("/") else path.parent / target
            if not place.exists():
                report.warnings.append(f"{rel}:{number}: broken link")
        for number, line in enumerate(text.splitlines(), 1):
            if HOME_PATH.search(line):
                report.warnings.append(f"{rel}:{number}: contains a home directory path")

        if path.name.startswith("_"):
            continue
        if path.name.endswith("PROGRESS.md"):
            if PROGRESS_MARK in text:
                report.errors.extend(f"{rel}: {problem}" for problem in check_progress(text))
                released[path.parent.resolve()] = fields(text).get("status") in ("Released", "Closed")
            else:
                unmarked += 1

    # The Wiki describes released behavior only.
    for rel, (path, text) in texts.items():
        if not rel.startswith("Wiki/Features/") or path.name.startswith("_"):
            continue
        history = section(text, "Changed in")
        if not history:
            report.warnings.append(f"{rel}: no 'Changed in' section")
        for _, target in links(history):
            folder = (path.parent / target).resolve().parent
            if released.get(folder) is False:
                report.errors.append(f"{rel}: describes work that is not released yet")

    # The dashboard is only useful if it is complete.
    if "Topics/_index.md" in texts:
        index, listing = texts["Topics/_index.md"]
        listed = {(index.parent / target).resolve() for _, target in links(listing)}
        for rel, (path, _) in texts.items():
            parts = pathlib.PurePosixPath(rel).parts
            is_topic = parts[0] == "Topics" and (len(parts) == 2 or (len(parts) == 3 and parts[2] == "README.md"))
            if is_topic and not path.name.startswith("_") and path.resolve() not in listed:
                report.warnings.append(f"{rel}: has no row in Topics/_index.md")

    if unmarked:
        report.notes.append(f"{unmarked} progress record(s) were not checked, the marker on the first line of the template is missing")
    unwritten = [rel for rel, (_, text) in texts.items() if "<!-- WRITE:" in text and "/_" not in f"/{rel}"]
    if unwritten:
        report.notes.append("still to write: " + ", ".join(unwritten))
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check an Almanac project.")
    parser.add_argument("path", nargs="?", default=str(pathlib.Path(__file__).resolve().parent.parent))
    parser.add_argument("--strict", action="store_true", help="treat warnings as errors")
    args = parser.parse_args(argv)
    root = pathlib.Path(args.path)
    if not root.is_dir():
        print("error: that folder does not exist", file=sys.stderr)
        return 2

    report = check_project(root)
    for label, items in (("error", report.errors), ("warning", report.warnings), ("note", report.notes)):
        for item in items:
            print(f"{label}: {item}")
    print(f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors or (args.strict and report.warnings) else 0


if __name__ == "__main__":
    sys.exit(main())
