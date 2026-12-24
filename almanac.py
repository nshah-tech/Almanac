#!/usr/bin/env python3
"""Install, upgrade and recover Almanac projects.

Run it from an Almanac checkout. That checkout is the version you install.

    python3 almanac.py parts           list the parts you can choose from
    python3 almanac.py init     PATH   set up a new or existing project
    python3 almanac.py upgrade  PATH   update a project, or add parts to it
    python3 almanac.py recover  PATH   undo an interrupted run

Every command that touches existing files prints a preview first and writes
nothing. The preview ends with the exact command that applies it. Standard
library only, no network access, no telemetry.
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import importlib.util
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys

VERSION = "1.0.0"
HOME = pathlib.Path(__file__).resolve().parent
TEMPLATE = HOME / "template"

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("almanac_doctor", TEMPLATE / "scripts" / "almanac_doctor.py")
doctor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doctor)

CONFIG, LOCAL, LOCK = doctor.CONFIG, doctor.LOCAL, doctor.LOCK
RECOVERY = doctor.RECOVERY
PARTIAL = RECOVERY + ".partial"
IGNORE = ".gitignore"

# File ownership, defined once. A project file is created if it is missing and
# never touched again. Every other file in template/ is managed: upgrades
# replace it while it is unedited and ask when it is not.
PROJECT_FILES = {
    "README.md",
    "PROJECT.md",
    "SETUP.md",
    "TODO.md",
    "Topics/_index.md",
    "Sprints/_index.md",
    "Sprints/small-changes.md",
    "Wiki/_index.md",
    "Decisions/_index.md",
    "Operations/_index.md",
    "Operations/KNOWN-FAILURE-MODES.md",
}
TOKENS = ("PROJECT_NAME", "PROJECT_DESCRIPTION", "WORK_ITEM_PREFIX", "MAP")

# What a project can choose. Files that match no part are always installed.
# Each part has a summary, the paths it owns and its rows for the project README.
PARTS = {
    "topics": ("one page per idea or task, with a dashboard", ("Topics/",),
               ("| What is going on, and what comes next | [Topics](Topics/_index.md) |",)),
    "delivery": ("proposals, progress records tied to revisions, and releases", ("Sprints/", "WORKFLOW.md", "TODO.md"),
                 ("| What is being changed | [Sprints](Sprints/_index.md) |",
                  "| How work moves here | [WORKFLOW.md](WORKFLOW.md) |")),
    "handbook": ("what the product is, its rules and how to run it", ("PROJECT.md", "SETUP.md"),
                 ("| What the product is | [PROJECT.md](PROJECT.md) |", "| How to run it | [SETUP.md](SETUP.md) |")),
    "wiki": ("what released features do today", ("Wiki/",),
             ("| What it does today | [Wiki](Wiki/_index.md) |",)),
    "decisions": ("lasting technical choices and their reasons", ("Decisions/",),
                  ("| Why it is built this way | [Decisions](Decisions/_index.md) |",)),
    "operations": ("incidents, runbooks and known kinds of failure", ("Operations/",),
                   ("| How it is operated | [Operations](Operations/_index.md) |",)),
    "skills": ("agent instructions for each delivery stage", (".agents/",), ()),
    "checks": ("the doctor, and a GitHub workflow that runs it", ("scripts/", ".github/"), ()),
}
PRESETS = {"lite": ["topics"], "full": list(PARTS)}
NEEDS = {"skills": "delivery"}

IGNORE_BEGIN = "# >>> almanac: machine-specific files"
IGNORE_END = "# <<< almanac"
IGNORE_LINES = (LOCAL, RECOVERY + "/", PARTIAL + "/")


class AlmanacError(Exception):
    """A problem the user can act on. Shown without a traceback."""


@dataclasses.dataclass
class Write:
    path: str
    old: str | None  # digest the file must still have, None if it must not exist
    data: bytes
    why: str


@dataclasses.dataclass
class Plan:
    writes: list
    conflicts: list
    notes: list

    def identity(self) -> str:
        lines = [f"{VERSION}"]
        lines += [f"{w.path}\0{w.old}\0{digest(w.data)}" for w in self.writes]
        lines += [f"conflict\0{path}\0{old}\0{new}" for path, old, new in self.conflicts]
        return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


# --- small helpers ---------------------------------------------------------------

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def to_json(data) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def locate(root: pathlib.Path, rel: str) -> pathlib.Path:
    """Resolve a project path, refusing anything ambiguous or outside the project."""
    parts = pathlib.PurePosixPath(rel).parts
    if not parts or rel.startswith("/") or "\\" in rel or ".." in parts:
        raise AlmanacError(f"unsafe path in plan: {rel}")
    here = root
    for index, part in enumerate(parts):
        if here.is_dir():
            for name in os.listdir(here):
                if name != part and name.casefold() == part.casefold():
                    shown = pathlib.PurePosixPath(*parts[:index], name)
                    raise AlmanacError(f"{shown} and {rel} differ only by letter case, rename one of them first")
        here = here / part
        if here.is_symlink():
            raise AlmanacError(f"{pathlib.PurePosixPath(*parts[:index + 1])} is a symbolic link, "
                               "Almanac does not write through links")
        if here.exists():
            last = index == len(parts) - 1
            if last and not here.is_file():
                raise AlmanacError(f"{rel} exists and is not a regular file")
            if not last and not here.is_dir():
                raise AlmanacError(f"{pathlib.PurePosixPath(*parts[:index + 1])} is a file, a folder is needed there")
    return here


def current(root: pathlib.Path, rel: str) -> bytes | None:
    path = locate(root, rel)
    return path.read_bytes() if path.exists() else None


def git_ok(root: pathlib.Path, *args: str) -> bool:
    return doctor.git(root, *args) == 0


def is_committed(root: pathlib.Path, rel: str) -> bool:
    """True when Git holds exactly what is on disk, so replacing it loses nothing."""
    return git_ok(root, "cat-file", "-e", f"HEAD:./{rel}") and git_ok(root, "diff", "--quiet", "HEAD", "--", rel)


def template_files() -> dict:
    files = {}
    for path in sorted(TEMPLATE.rglob("*")):
        rel = path.relative_to(TEMPLATE).as_posix()
        if path.is_symlink():
            raise AlmanacError(f"template contains a symbolic link: {rel}")
        if path.is_file() and "__pycache__" not in path.parts and path.name != ".DS_Store":
            files[rel] = path.read_bytes()
    # The framework licence travels with the framework, never as the project's LICENSE.
    files[".almanac/LICENSE"] = (HOME / "LICENSE").read_bytes()
    return files


def part_of(rel: str) -> str | None:
    for name, (_, paths, _) in PARTS.items():
        if any(rel == p or (p.endswith("/") and rel.startswith(p)) for p in paths):
            return name
    return None


def choose_parts(text: str) -> list:
    """Turn 'lite', 'full' or 'topics,wiki' into an ordered list of parts."""
    wanted = set()
    for name in text.replace(",", " ").split():
        if name not in PARTS and name not in PRESETS:
            raise AlmanacError(f"there is no part called {name}, choose from: " + ", ".join([*PRESETS, *PARTS]))
        wanted.update(PRESETS.get(name, [name]))
    if not wanted & {"topics", "delivery"}:
        raise AlmanacError("choose topics, delivery or both, so that work has a place to live")
    for name, other in NEEDS.items():
        if name in wanted and other not in wanted:
            raise AlmanacError(f"the {name} part needs the {other} part")
    return [name for name in PARTS if name in wanted]


def project_map(parts: list) -> str:
    rows = [row for name in parts for row in PARTS[name][2]]
    return "\n".join(["| To find out | Go to |", "| --- | --- |", *rows])


def render(data: bytes, values: dict) -> bytes:
    """Fill the known tokens in one pass, so a value that looks like a token stays text."""
    pattern = re.compile("{{(" + "|".join(TOKENS) + ")}}")
    return pattern.sub(lambda match: values[match.group(1)], data.decode("utf-8")).encode("utf-8")


def with_ignore_rules(data: bytes | None) -> bytes:
    text = (data or b"").decode("utf-8", "surrogateescape")
    newline = "\r\n" if "\r\n" in text else "\n"
    block = newline.join((IGNORE_BEGIN, *IGNORE_LINES, IGNORE_END)) + newline
    start, end = text.find(IGNORE_BEGIN), text.find(IGNORE_END)
    if (start < 0) != (end < 0) or end < start:
        raise AlmanacError(f"{IGNORE} has a damaged almanac block, repair or remove its marker lines")
    if start >= 0:
        rest = text[end + len(IGNORE_END):]
        text = text[:start] + block + rest[len(newline):] if rest.startswith(newline) else text[:start] + block + rest
    else:
        if text and not text.endswith("\n"):
            text += newline
        text += (newline if text else "") + block
    return text.encode("utf-8", "surrogateescape")


# --- configuration -----------------------------------------------------------------

def clean(label: str, text: str) -> str:
    text = text.strip()
    if any(ord(c) < 32 or ord(c) == 127 for c in text):
        raise AlmanacError(f"{label} must be a single line of text")
    return text


def new_config(name: str, description: str, prefix: str, repo_args: list, allowed=()) -> tuple:
    """Build shared and local settings. Machine paths only ever reach the local one."""
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", prefix):
        raise AlmanacError("the work item prefix must be capital letters and digits, for example TASK")
    repos, local_repos = [], {}
    for item in repo_args:
        alias, _, path = item.partition("=")
        alias, path = clean("a repository name", alias), clean("a repository path", path)
        if not alias:
            raise AlmanacError("use --repo NAME=PATH or --repo NAME")
        repo = {"name": alias}
        if path and doctor.is_machine_path(path):
            local_repos[alias] = path
        elif path:
            repo["path"] = path
        repos.append(repo)
    permissions = dict(doctor.DEFAULT_PERMISSIONS)
    for permission in allowed:
        if permission not in permissions or permission in doctor.ALWAYS_ASK:
            free = [p for p in permissions if p not in doctor.ALWAYS_ASK]
            raise AlmanacError(f"{permission} cannot be allowed in advance, choose from: " + ", ".join(free))
        permissions[permission] = "allowed"
    config = {
        "project": {"name": clean("the project name", name), "description": clean("the description", description)},
        "workItemPrefix": prefix,
        "tracker": {"enabled": False},
        "repos": repos,
        "release": {"productionBranch": "main"},
        "permissions": permissions,
    }
    return config, ({"repos": local_repos} if local_repos else None)


# --- planning -------------------------------------------------------------------------

def read_lock(root: pathlib.Path) -> dict | None:
    data = current(root, LOCK)
    if data is None:
        return None
    try:
        lock = json.loads(data)
        files = lock["files"]
        ok = lock["format"] == 1 and set(lock["parts"]) <= set(PARTS) and all(isinstance(v, str) for v in files.values())
        numbers = tuple(int(n) for n in lock["version"].split("."))
    except (ValueError, KeyError, TypeError, AttributeError):
        ok = False
    if not ok:
        raise AlmanacError(f"{LOCK} is damaged, restore it from Git")
    if numbers > tuple(int(n) for n in VERSION.split(".")):
        raise AlmanacError(f"this project uses Almanac {lock['version']}, newer than this checkout ({VERSION})")
    return lock


def build_plan(root: pathlib.Path, config, local, lock, parts, decisions, extra=()) -> Plan:
    """Decide what happens to every file. Reads only."""
    base = lock["files"] if lock else {}
    plan = Plan(list(extra), [], [])
    recorded, edited = {}, []
    added = [p for p in parts if not lock or p not in lock["parts"]]
    own_readme = lock is not None  # then the map of parts has to be added by hand

    ignore = current(root, IGNORE)
    wanted = with_ignore_rules(ignore)
    if wanted != ignore:
        # First, so the local file is never visible to Git.
        plan.writes.insert(0, Write(IGNORE, digest(ignore) if ignore is not None else None, wanted, "ignore rules"))

    values = {
        "PROJECT_NAME": config["project"]["name"],
        "PROJECT_DESCRIPTION": config["project"].get("description") or "",
        "WORK_ITEM_PREFIX": config.get("workItemPrefix") or "TASK",
        "MAP": project_map(parts),
    }
    unknown = set(decisions) - {"all"}
    rest = decisions.get("all")  # only for files that would otherwise need a decision

    def replace(rel, have, data):
        if have is not None and not is_committed(root, rel):
            raise AlmanacError(f"cannot take the new {rel}: your version is not committed, so it would be lost")
        plan.writes.append(Write(rel, have, data, "replaced, as you chose"))

    for rel, data in template_files().items():
        part = part_of(rel)
        if part and part not in parts:
            continue
        if rel in PROJECT_FILES:
            if lock and part not in added:
                continue
            try:
                mine = current(root, rel)
            except AlmanacError as error:
                if "letter case" not in str(error):
                    raise
                mine = b""
            if mine is None:
                plan.writes.append(Write(rel, None, render(data, values), "new, yours to edit"))
            else:
                plan.notes.append(f"kept your existing {rel}")
                own_readme = own_readme or rel == "README.md"
            continue

        mine = current(root, rel)
        new, was = digest(data), base.get(rel)
        have = digest(mine) if mine is not None else None
        recorded[rel] = new
        choice = decisions.get(rel)
        unknown.discard(rel)
        if have == new:
            continue
        if have is None and was is None:
            plan.writes.append(Write(rel, None, data, "new"))
        elif have is not None and have == was:
            plan.writes.append(Write(rel, have, data, "updated"))
        elif choice == "take":
            replace(rel, have, data)
        elif have is None:
            if was != new:
                plan.notes.append(f"{rel} has a new version, you removed yours, use --take to restore it")
        elif was == new:
            edited.append(rel)
        elif (choice or rest) == "take":
            replace(rel, have, data)
        elif (choice or rest) == "keep":
            plan.notes.append(f"keeping your {rel}")
        else:
            plan.conflicts.append((rel, have, new))
    if unknown:
        raise AlmanacError("not a file Almanac manages: " + ", ".join(sorted(unknown)))
    if own_readme:
        for row in (row for name in added for row in PARTS[name][2]):
            plan.notes.append(f"README.md is yours, you may want to add this row: {row}")
    if edited:
        plan.notes.append(f"{len(edited)} file(s) you edited have no new version and stay as they are")
    for rel in sorted(set(base) - set(recorded)):
        plan.notes.append(f"{rel} is no longer part of Almanac, delete it if you do not need it")

    if local is not None:
        if (root / LOCAL).exists():
            raise AlmanacError(f"{LOCAL} already exists, move it aside first so nothing in it is lost")
        if git_ok(root, "ls-files", "--error-unmatch", "--", LOCAL):
            raise AlmanacError(f"{LOCAL} is tracked by Git, remove it from the index first")
        plan.writes.append(Write(LOCAL, None, to_json(local), "this machine only, ignored by Git"))

    # Last, so an unfinished run never claims the new version.
    before = current(root, LOCK)
    after = to_json({"format": 1, "version": VERSION, "parts": parts, "files": recorded})
    if before != after:
        plan.writes.append(Write(LOCK, digest(before) if before is not None else None, after, "installed version"))
    return plan


# --- applying and recovering --------------------------------------------------------------

def write_synced(path: pathlib.Path, data: bytes) -> None:
    with open(path, "xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())


def discard(folder: pathlib.Path) -> None:
    """Remove a folder this tool created, and only if it holds nothing else."""
    if not folder.exists():
        return
    if folder.is_symlink() or set(os.listdir(folder)) - {"old", "new", "journal.json"}:
        raise AlmanacError(f"{folder.name} contains files Almanac did not create, move them first")
    shutil.rmtree(folder)


def apply(root: pathlib.Path, writes: list) -> None:
    """Replace files one at a time behind a journal, undoing all of them on any failure."""
    made = [str(p) for p in (root, *root.parents) if not p.exists()]
    root.mkdir(parents=True, exist_ok=True)
    partial, recovery = root / PARTIAL, root / RECOVERY
    discard(partial)

    folders = set()
    for write in writes:
        for parent in pathlib.PurePosixPath(write.path).parents:
            if str(parent) != "." and not (root / parent).exists():
                folders.add(str(parent))
    try:
        (partial / "old").mkdir(parents=True)
        (partial / "new").mkdir()
        entries = []
        for index, write in enumerate(writes):
            path = locate(root, write.path)
            mine = path.read_bytes() if path.exists() else None
            if (digest(mine) if mine is not None else None) != write.old:
                raise AlmanacError(f"{write.path} changed since the preview, run the preview again")
            write_synced(partial / "new" / str(index), write.data)
            if mine is not None:
                write_synced(partial / "old" / str(index), mine)
                shutil.copymode(path, partial / "old" / str(index))
                shutil.copymode(path, partial / "new" / str(index))
            entries.append({"path": write.path, "old": write.old, "new": digest(write.data)})
        journal = {"format": 1, "entries": entries, "folders": sorted(folders)}
        write_synced(partial / "journal.json", to_json(journal))
        os.rename(partial, recovery)
    except BaseException:
        if partial.exists():
            shutil.rmtree(partial)
        remove_empty(made)
        raise

    try:
        for index, write in enumerate(writes):
            path = locate(root, write.path)
            mine = path.read_bytes() if path.exists() else None
            if (digest(mine) if mine is not None else None) != write.old:
                raise AlmanacError(f"{write.path} changed while files were being replaced")
            path.parent.mkdir(parents=True, exist_ok=True)
            os.replace(recovery / "new" / str(index), path)
    except BaseException as error:
        restore(root)
        remove_empty(made)
        if isinstance(error, OSError):
            raise AlmanacError(f"could not replace files ({error.strerror or error}), everything was put back") from error
        raise
    os.rename(recovery, partial)
    shutil.rmtree(partial)


def remove_empty(folders) -> None:
    for folder in sorted(folders, key=len, reverse=True):
        try:
            os.rmdir(folder)
        except OSError:
            pass  # not empty or already gone


def restore(root: pathlib.Path) -> int:
    """Put back every file named in the journal. Checks everything before changing anything."""
    recovery = root / RECOVERY
    try:
        journal = json.loads((recovery / "journal.json").read_bytes())
        entries, folders = journal["entries"], journal["folders"]
        if journal["format"] != 1:
            raise ValueError("unknown journal format")
    except (OSError, ValueError, KeyError, TypeError):
        raise AlmanacError(f"{RECOVERY} is damaged, saved copies of your files are in {RECOVERY}/old") from None

    todo, blocked = [], []
    for index, entry in enumerate(entries):
        if (recovery / "new" / str(index)).exists():
            continue  # still staged, so the project file was never replaced
        path = locate(root, entry["path"])
        have = digest(path.read_bytes()) if path.exists() else None
        saved = recovery / "old" / str(index)
        if have == entry["old"]:
            continue
        if have != entry["new"]:
            blocked.append(entry["path"])
        elif entry["old"] is not None and (not saved.is_file() or digest(saved.read_bytes()) != entry["old"]):
            blocked.append(entry["path"])
        else:
            todo.append((index, entry, path))
    if blocked:
        raise AlmanacError("these files changed after the interruption, so nothing was restored: "
                           + ", ".join(blocked) + f". Earlier copies are in {RECOVERY}/old")

    for index, entry, path in reversed(todo):
        if entry["old"] is None:
            path.unlink()
        else:
            # Copy, then swap, so an interrupted recovery can simply run again.
            spare = recovery / "new" / f"restore-{index}"
            shutil.copy2(recovery / "old" / str(index), spare)
            os.replace(spare, path)
    remove_empty(str(locate_folder(root, f)) for f in folders)
    os.rename(recovery, root / PARTIAL)
    shutil.rmtree(root / PARTIAL)
    return len(todo)


def locate_folder(root: pathlib.Path, rel: str) -> pathlib.Path:
    if rel.startswith("/") or ".." in pathlib.PurePosixPath(rel).parts:
        raise AlmanacError(f"unsafe path in {RECOVERY}")
    return root / rel


# --- commands ----------------------------------------------------------------------------

def prepare(path: str) -> pathlib.Path:
    root = pathlib.Path(path).expanduser().resolve()
    if root == HOME or HOME in root.parents or root in HOME.parents:
        raise AlmanacError("choose a project folder that is separate from this Almanac checkout")
    if root.exists() and not root.is_dir():
        raise AlmanacError("the target is a file, a folder is needed")
    if (root / RECOVERY).exists():
        raise AlmanacError("an earlier run was interrupted, run the recover command first")
    return root


def choices(args) -> dict:
    result = {}
    for choice, paths in (("keep", args.keep), ("take", args.take)):
        for rel in paths:
            rel = pathlib.PurePosixPath(rel).as_posix()
            if result.get(rel, choice) != choice:
                raise AlmanacError(f"{rel} is listed under both --keep and --take")
            result[rel] = choice
    return result


def repeat(args) -> list:
    """The command line that leads to the same plan, including answers typed at a prompt."""
    words = [args.command, args.path]
    for flag in ("name", "description", "prefix", "parts", "add"):
        if getattr(args, flag, None):
            words.append(f"--{flag}={getattr(args, flag)}")
    for flag in ("repo", "allow", "keep", "take"):
        words += [f"--{flag}={item}" for item in getattr(args, flag, [])]
    return words


def finish(root, plan, args, fresh=False) -> int:
    """Print the preview, or apply it when the caller names the same plan."""
    for title, wanted in (("Create", True), ("Change", False)):
        items = [w for w in plan.writes if (w.old is None) == wanted]
        if items:
            print(f"{title} {len(items)} file(s):")
            for write in items:
                print(f"  {write.path}  ({write.why})")
    for note in plan.notes:
        print(f"Note: {note}")

    if plan.conflicts:
        print(f"\n{len(plan.conflicts)} file(s) differ from the new version and need your decision:")
        for path, _, _ in plan.conflicts:
            print(f"  {path}")
        print("\nCompare each one with the same path under template/ in this checkout.")
        print("To combine both, edit your file first and then keep it. Add for each file:")
        print("  --keep FILE   leave yours as it is")
        print("  --take FILE   replace yours with the new version (yours must be committed)")
        print("Use 'all' instead of a file name for every file that is still undecided.")
        print("\nNothing was changed.")
        return 3
    if not plan.writes:
        print("Already up to date.")
        return 0

    identity = plan.identity()
    if not fresh and args.apply != identity:
        if args.apply:
            print("\nThe plan is different from the one you approved.")
        print("\nNothing was changed. To apply exactly this plan:")
        print("  " + shlex.join(["python3", sys.argv[0], *repeat(args), "--apply", identity]))
        return 3 if args.apply else 0

    apply(root, plan.writes)
    print(f"\nDone. Almanac {VERSION} is in place.")
    return 0


def ask(prompt: str, default: str = "") -> str:
    reply = input(f"{prompt}{f' [{default}]' if default else ''}: ").strip()
    return reply or default


def command_parts(args) -> int:
    for name, (summary, _, _) in PARTS.items():
        print(f"  {name:<11}{summary}" + (f" (needs {NEEDS[name]})" if name in NEEDS else ""))
    print("  lite       just topics\n  full       everything")
    return 0


def command_init(args) -> int:
    root = prepare(args.path)
    if (root / LOCK).exists():
        raise AlmanacError("this project already uses Almanac, run upgrade")
    if (root / CONFIG).exists():
        raise AlmanacError(f"{CONFIG} exists but {LOCK} does not. Restore {LOCK} from Git, or move {CONFIG} aside")
    if not args.name:
        if not sys.stdin.isatty():
            raise AlmanacError("--name is required when there is no terminal to ask on")
        args.name = ask("Project name")
        args.description = args.description or ask("What it does, in one line")
        args.prefix = args.prefix or ask("Prefix for work items", "TASK")
        if not args.parts:
            command_parts(args)
            args.parts = ask("Parts, separated by commas", "lite")
    if not args.name.strip():
        raise AlmanacError("a project name is required")
    parts = choose_parts(args.parts or "lite")
    config, local = new_config(args.name, args.description or "", args.prefix or "TASK", args.repo, args.allow)
    require_valid(config, local)
    extra = [Write(CONFIG, None, to_json(config), "shared settings")]
    fresh = not root.exists() or not (set(os.listdir(root)) - {".git"})
    plan = build_plan(root, config, local, None, parts, choices(args), extra)
    code = finish(root, plan, args, fresh)
    if code == 0 and (root / LOCK).exists():
        print("Next: read AGENTS.md, or ask your agent to. Add more parts at any time with upgrade --add.")
        if "AGENTS.md" in args.keep:
            print("You kept your own AGENTS.md. Copy what you need from template/AGENTS.md in this checkout.")
    return code


def require_valid(config, local) -> None:
    names = [r["name"] for r in config["repos"]]
    problems = doctor.check_config(config) + (doctor.check_local(local, names) if local else [])
    if problems:
        raise AlmanacError("the settings are not valid, nothing was changed:\n  " + "\n  ".join(problems))


def command_upgrade(args) -> int:
    root = prepare(args.path)
    lock = read_lock(root) if root.exists() else None
    if lock is None:
        raise AlmanacError(f"{LOCK} is missing. Restore it from Git, or run init for a new project")
    config, problem = doctor.load_json(root / CONFIG)
    problems = [problem] if problem else doctor.check_config(config)
    if problems:
        raise AlmanacError("fix the shared config first:\n  " + "\n  ".join(problems))
    parts = choose_parts(" ".join([*lock["parts"], args.add or ""]))
    print(f"Almanac {VERSION}" if lock["version"] == VERSION else f"Almanac {lock['version']} to {VERSION}")
    return finish(root, build_plan(root, config, None, lock, parts, choices(args)), args)


def command_recover(args) -> int:
    root = pathlib.Path(args.path).expanduser().resolve()
    if not (root / RECOVERY).exists():
        print("Nothing to recover.")
        return 0
    count = restore(root)
    print(f"Restored {count} file(s). The project is as it was before the interrupted run.")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Install, upgrade and recover Almanac projects.")
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("parts", help="list the parts you can choose from")
    listing.set_defaults(run=command_parts)
    for name, function, text in (
        ("init", command_init, "set up a new or existing project"),
        ("upgrade", command_upgrade, "update a project to this version, or add parts to it"),
        ("recover", command_recover, "undo an interrupted run"),
    ):
        sub = commands.add_parser(name, help=text, description=text)
        sub.set_defaults(run=function)
        sub.add_argument("path", help="project folder")
        if name == "recover":
            continue
        sub.add_argument("--keep", action="append", default=[], metavar="FILE", help="leave your version of FILE, or 'all' undecided files")
        sub.add_argument("--take", action="append", default=[], metavar="FILE", help="use the new version of FILE, or 'all' undecided files")
        sub.add_argument("--apply", metavar="PLAN", help="apply the plan with this id, as printed by the preview")
        if name == "upgrade":
            sub.add_argument("--add", metavar="PARTS", help="also install these parts")
        if name == "init":
            sub.add_argument("--name", help="project name")
            sub.add_argument("--parts", help="lite, full or a comma-separated list, default lite")
            sub.add_argument("--allow", action="append", default=[], metavar="PERMISSION",
                             help="let agents do this without asking, for example commit")
            sub.add_argument("--description", help="one line on what it does")
            sub.add_argument("--prefix", help="prefix for work items, default TASK")
            sub.add_argument("--repo", action="append", default=[], metavar="NAME[=PATH]",
                             help="a code repository, repeat for more")
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except AlmanacError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error.strerror or error}. If files were being replaced, run recover", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nstopped", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
