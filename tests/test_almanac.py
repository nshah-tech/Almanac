"""Tests for almanac.py and the doctor. Temporary folders only, no network."""

from __future__ import annotations

import contextlib
import io
import itertools
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HOME = pathlib.Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HOME))
import almanac  # noqa: E402

doctor = almanac.doctor
EXAMPLE = HOME / "examples" / "invoice-import"
SETUP = HOME / ".agents/skills/almanac-setup/SKILL.md"
RECORD = "Sprints/v1.2.0/ACME-412-InvoiceImport/PROGRESS.md"
PROPOSAL = "Sprints/v1.2.0/ACME-412-InvoiceImport/ACME-412-InvoiceImport.md"

# Distinctive private values that must never reach shared files or output.
SECRET_HOME = "/home/zz-private-user"
SECRET_SITE = "zz-private-site.example"


def snapshot(root: pathlib.Path) -> dict:
    return {
        p.relative_to(root).as_posix(): p.read_bytes()
        for p in sorted(root.rglob("*"))
        if p.is_file() and ".git" not in p.relative_to(root).parts
    }


class Case(unittest.TestCase):
    def setUp(self):
        holder = tempfile.TemporaryDirectory(prefix="almanac test ")
        self.addCleanup(holder.cleanup)
        self.tmp = pathlib.Path(holder.name).resolve()
        self.root = self.tmp / "project"
        # Ignore the machine's own Git settings and hooks.
        quiet = mock.patch.dict(os.environ, {
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
        })
        quiet.start()
        self.addCleanup(quiet.stop)

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = almanac.main([str(a) for a in args])
        return code, out.getvalue()

    def apply(self, *args):
        """Preview, check that nothing was written, then apply the printed plan."""
        root = pathlib.Path(args[1])
        before = snapshot(root)
        code, out = self.run_cli(*args)
        self.assertEqual(code, 0, out)
        self.assertEqual(snapshot(root), before, "a preview must not write")
        found = re.search(r"--apply (\w+)", out)
        self.assertTrue(found, out)
        code, out = self.run_cli(*args, "--apply", found.group(1))
        self.assertEqual(code, 0, out)
        return out

    def init(self, *extra, parts="full"):
        code, out = self.run_cli("init", self.root, "--name", "Demo", "--description", "A demo",
                                 "--parts", parts, *extra)
        self.assertEqual(code, 0, out)
        return out

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True).stdout

    def commit(self):
        if not (self.root / ".git").exists():
            self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "save")

    def assert_healthy(self):
        report = doctor.check_project(self.root)
        self.assertEqual((report.errors, report.warnings), ([], []))

    @contextlib.contextmanager
    def new_version(self, changes=None, remove=(), version="1.1.0"):
        """Run as if from a newer Almanac checkout."""
        home = self.tmp / f"almanac-{version}"
        shutil.copytree(HOME / "template", home / "template")
        shutil.copy(HOME / "LICENSE", home)
        for rel, text in (changes or {}).items():
            (home / "template" / rel).parent.mkdir(parents=True, exist_ok=True)
            (home / "template" / rel).write_text(text, encoding="utf-8")
        for rel in remove:
            (home / "template" / rel).unlink()
        with mock.patch.multiple(almanac, HOME=home, TEMPLATE=home / "template", VERSION=version):
            yield home


class TemplateTests(Case):
    def test_ownership_list_matches_template(self):
        files = almanac.template_files()
        self.assertEqual(almanac.PROJECT_FILES - set(files), set())

    def test_managed_files_have_no_tokens(self):
        for rel, data in almanac.template_files().items():
            if rel not in almanac.PROJECT_FILES:
                self.assertNotRegex(data.decode(), r"\{\{[A-Z_]+\}\}", rel)

    def test_own_documents_have_working_links(self):
        for path in [*HOME.glob("*.md"), *HOME.glob("docs/*.md"), *EXAMPLE.glob("*.md"), SETUP]:
            for number, target in doctor.links(path.read_text(encoding="utf-8")):
                self.assertTrue((path.parent / target).exists(), f"{path.name}:{number} {target}")

    def test_skills_describe_themselves(self):
        folders = sorted((HOME / "template/.agents/skills").glob("*/SKILL.md"))
        self.assertEqual(len(folders), 7)
        for path in folders:
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(f"---\nname: {path.parent.name}\ndescription: "), path)


class InitTests(Case):
    def test_new_project_is_healthy_without_tracker_or_network(self):
        with mock.patch("socket.socket", side_effect=AssertionError("network used")):
            self.init()
            self.assert_healthy()
        self.assertFalse((self.root / "almanac.local.json").exists())
        self.assertFalse((self.root / "LICENSE").exists(), "the project's licence is the owner's choice")
        self.assertNotIn("{{", (self.root / "README.md").read_text())

    def test_installed_doctor_runs_by_itself(self):
        self.init()
        done = subprocess.run([sys.executable, "scripts/almanac_doctor.py"], cwd=self.root,
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertNotIn(str(self.tmp), done.stdout)

    def test_quotes_spaces_and_other_alphabets(self):
        name, text = 'Zoë\'s "Big" \\ Büro 名前', 'Says "hi" & {{PROJECT_NAME}} $HOME `x`'
        code, out = self.run_cli("init", self.root, "--name", name, "--description", text,
                                 "--parts", "full", "--repo", "my api=../my api", "--repo", 'ü"i=../ü"i')
        self.assertEqual(code, 0, out)
        config = json.loads((self.root / "almanac.config.json").read_text(encoding="utf-8"))
        self.assertEqual(config["project"], {"name": name, "description": text})
        self.assertEqual([r["path"] for r in config["repos"]], ["../my api", '../ü"i'])
        self.assertIn(text, (self.root / "PROJECT.md").read_text(encoding="utf-8"))
        self.assert_healthy()

    def test_control_characters_are_refused_before_writing(self):
        code, out = self.run_cli("init", self.root, "--name", "a\nb")
        self.assertEqual(code, 1, out)
        self.assertFalse(self.root.exists())

    def test_machine_paths_stay_local(self):
        results = []
        for user in ("zz-private-user", "zz-other-user"):
            self.root = self.tmp / user
            self.init("--repo", f"api=/home/{user}/code/api", "--repo", "ui=../ui")
            files = snapshot(self.root)
            local = json.loads(files.pop("almanac.local.json"))
            self.assertEqual(local, {"repos": {"api": f"/home/{user}/code/api"}})
            for rel, data in files.items():
                self.assertNotIn(user.encode(), data, rel)
            results.append(files)
            self.commit()
            self.assertNotIn("almanac.local.json", self.git("ls-files"))
            self.assert_healthy()
        self.assertEqual(*results)

    def test_existing_project_keeps_its_files(self):
        self.root.mkdir()
        mine = {"README.md": b"# Mine\r\n", "LICENSE": b"All rights reserved\n",
                ".gitignore": b"dist/", "src/app.py": b"print(1)\n"}
        for rel, data in mine.items():
            (self.root / rel).parent.mkdir(exist_ok=True)
            (self.root / rel).write_bytes(data)
        self.apply("init", self.root, "--name", "Demo")
        after = snapshot(self.root)
        for rel in ("README.md", "LICENSE", "src/app.py"):
            self.assertEqual(after[rel], mine[rel])
        self.assertTrue(after[".gitignore"].startswith(b"dist/\n"))
        self.assertIn(b"almanac.local.json", after[".gitignore"])

    def test_collision_needs_a_decision(self):
        self.root.mkdir()
        (self.root / "AGENTS.md").write_text("my rules\n")
        before = snapshot(self.root)
        args = ("init", self.root, "--name", "Demo")
        code, out = self.run_cli(*args)
        self.assertEqual((code, snapshot(self.root)), (3, before), out)
        self.assertIn("AGENTS.md", out)
        code, out = self.run_cli(*args, "--take", "AGENTS.md")
        self.assertEqual((code, snapshot(self.root)), (1, before), "uncommitted work must not be replaced")
        self.apply(*args, "--keep", "AGENTS.md")
        self.assertEqual((self.root / "AGENTS.md").read_text(), "my rules\n")

    def test_refuses_links_and_case_clashes(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        self.root.mkdir()
        (self.root / "Topics").symlink_to(outside, target_is_directory=True)
        code, out = self.run_cli("init", self.root, "--name", "Demo")
        self.assertEqual(code, 1)
        self.assertIn("symbolic link", out)
        (self.root / "Topics").unlink()
        (self.root / "agents.md").write_text("x")
        code, out = self.run_cli("init", self.root, "--name", "Demo")
        self.assertEqual(code, 1)
        self.assertIn("letter case", out)
        self.assertEqual(list(outside.iterdir()), [])

    def test_refuses_its_own_checkout(self):
        for path in (HOME, HOME / "docs", HOME.parent):
            code, _ = self.run_cli("init", path, "--name", "Demo")
            self.assertEqual(code, 1)


class PartsTests(Case):
    def parts(self):
        return json.loads((self.root / almanac.LOCK).read_text())["parts"]

    def test_lite_is_the_default_and_small(self):
        code, out = self.run_cli("init", self.root, "--name", "Demo")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.parts(), ["topics"])
        self.assertEqual(set(snapshot(self.root)), {
            ".almanac/LICENSE", ".almanac/lock.json", ".gitignore", "AGENTS.md", "CLAUDE.md", "README.md",
            "Topics/_index.md", "Topics/_template.md", "almanac.config.json"})
        self.assert_healthy()

    def test_every_valid_choice_is_healthy(self):
        count = 0
        with mock.patch.object(almanac.os, "fsync"):  # speed only, durability is not tested here
            for size in range(1, len(almanac.PARTS) + 1):
                for names in itertools.combinations(almanac.PARTS, size):
                    try:
                        almanac.choose_parts(",".join(names))
                    except almanac.AlmanacError:
                        continue
                    count += 1
                    with self.subTest(parts=names):
                        self.root = self.tmp / f"choice-{count}"
                        self.init(parts=",".join(names))
                        self.assert_healthy()
                        found = {almanac.part_of(rel) for rel in snapshot(self.root)} - {None}
                        self.assertEqual(found, set(names))
        # 256 choices, without the 64 that lack both homes and the 64 with skills but no delivery,
        # of which 32 are the same.
        self.assertEqual(count, 160)

    def test_impossible_choices_are_refused_before_writing(self):
        for parts, reason in (("wiki", "topics, delivery"), ("topics,skills", "needs the delivery"),
                              ("topics,nonsense", "no part called nonsense"), (" , ", "topics, delivery")):
            code, out = self.run_cli("init", self.root, "--name", "Demo", "--parts", parts)
            self.assertEqual(code, 1, out)
            self.assertIn(reason, out)
            self.assertFalse(self.root.exists())

    def test_parts_can_be_added_later(self):
        self.init(parts="lite")
        (self.root / "README.md").write_text("mine\n")
        (self.root / "Topics/_index.md").write_text("# Mine\n")
        out = self.apply("upgrade", self.root, "--add", "wiki,decisions")
        self.assertIn("[Wiki](Wiki/_index.md)", out)
        self.assertEqual(self.parts(), ["topics", "wiki", "decisions"])
        self.assertTrue((self.root / "Wiki/_index.md").exists())
        self.assertFalse((self.root / "Sprints").exists())
        self.assertEqual((self.root / "README.md").read_text(), "mine\n")
        self.assertEqual((self.root / "Topics/_index.md").read_text(), "# Mine\n")
        self.assert_healthy()
        self.assertIn("Already up to date", self.run_cli("upgrade", self.root, "--add", "wiki")[1])
        self.assertEqual(self.run_cli("upgrade", self.root, "--add", "skills")[0], 1)

    def test_adding_a_part_does_not_replace_what_is_there(self):
        self.init(parts="lite")
        (self.root / "Wiki").mkdir()
        (self.root / "Wiki/_index.md").write_text("our wiki\n")
        (self.root / "WORKFLOW.md").write_text("our workflow\n")
        self.apply("upgrade", self.root, "--add", "wiki")
        self.assertEqual((self.root / "Wiki/_index.md").read_text(), "our wiki\n")
        before = snapshot(self.root)
        code, out = self.run_cli("upgrade", self.root, "--add", "delivery")
        self.assertEqual((code, snapshot(self.root)), (3, before), out)
        self.assertIn("WORKFLOW.md", out)

    def test_upgrade_does_not_install_other_parts(self):
        self.init(parts="lite")
        with self.new_version({"AGENTS.md": "new\n", "WORKFLOW.md": "new\n"}):
            self.apply("upgrade", self.root)
        self.assertEqual((self.root / "AGENTS.md").read_text(), "new\n")
        self.assertFalse((self.root / "WORKFLOW.md").exists())
        self.assertEqual(self.parts(), ["topics"])

    def test_readme_links_to_the_chosen_parts(self):
        self.init(parts="topics,wiki")
        text = (self.root / "README.md").read_text()
        self.assertIn("Topics/_index.md", text)
        self.assertIn("Wiki/_index.md", text)
        self.assertNotIn("Sprints", text)

    def test_own_readme_is_kept_and_the_links_are_offered(self):
        self.root.mkdir()
        (self.root / "README.md").write_text("mine\n")
        out = self.apply("init", self.root, "--name", "Demo", "--parts", "lite")
        self.assertIn("[Topics](Topics/_index.md)", out)
        self.assertEqual((self.root / "README.md").read_text(), "mine\n")

    def test_permissions_can_be_chosen_at_setup(self):
        self.init("--allow", "commit", "--allow", "createBranch", parts="lite")
        granted = json.loads((self.root / "almanac.config.json").read_text())["permissions"]
        self.assertEqual({k for k, v in granted.items() if v == "allowed"}, {"editFiles", "commit", "createBranch"})
        for name in (*doctor.ALWAYS_ASK, "nonsense"):
            other = self.tmp / "other"
            code, out = self.run_cli("init", other, "--name", "x", "--allow", name)
            self.assertEqual(code, 1, out)
            self.assertFalse(other.exists())

    def test_dashboard_must_list_every_topic(self):
        self.init(parts="lite")
        (self.root / "Topics/Search.md").write_text("# Search\n")
        (self.root / "Topics/Maps").mkdir()
        (self.root / "Topics/Maps/README.md").write_text("# Maps\n")
        (self.root / "Topics/Maps/notes.md").write_text("# Notes\n")
        self.assertEqual(sorted(doctor.check_project(self.root).warnings), [
            "Topics/Maps/README.md: has no row in Topics/_index.md", "Topics/Search.md: has no row in Topics/_index.md"])
        with open(self.root / "Topics/_index.md", "a") as index:
            index.write("| [Search](Search.md) | Idea | Ask |\n| [Maps](Maps/README.md) | Idea | Ask |\n")
        self.assert_healthy()

    def test_documents_describe_the_real_parts(self):
        out = self.run_cli("parts")[1]
        for name in almanac.PARTS:
            self.assertIn(f"\n  {name}", "\n" + out)
        for path in (HOME / "README.md", HOME / "docs/PARTS.md"):
            rows = re.findall(r"^\| `(\w+)` \|", path.read_text(encoding="utf-8"), re.M)
            self.assertEqual(rows, list(almanac.PARTS), path.name)

    def test_documented_commands_are_accepted(self):
        """Run every init and upgrade command from the documents in a temporary folder."""
        seen = 0
        for path in (HOME / "README.md", SETUP, HOME / "docs/PARTS.md", HOME / "docs/UPGRADING.md"):
            for line in re.findall(r"^ *python3 (?:almanac/)?almanac\.py ((?:init|upgrade) .+)$",
                                   path.read_text(encoding="utf-8"), re.M):
                seen += 1
                with self.subTest(file=path.name, command=line):
                    command, _, *rest = shlex.split(line)
                    target = self.tmp / f"documented-{seen}"
                    if command == "upgrade":
                        self.assertEqual(self.run_cli("init", target, "--name", "Demo")[0], 0)
                    code, out = self.run_cli(command, target, *rest)
                    self.assertEqual(code, 0, out)
        self.assertGreaterEqual(seen, 8)


class UpgradeTests(Case):
    def test_same_version_is_quiet(self):
        self.init()
        before = snapshot(self.root)
        code, out = self.run_cli("upgrade", self.root)
        self.assertEqual((code, snapshot(self.root)), (0, before))
        self.assertIn("Already up to date", out)

    def test_updates_unedited_and_leaves_project_files(self):
        self.init()
        (self.root / "PROJECT.md").write_text("our product\n")
        (self.root / "Wiki/Features/Thing.md").write_text("# Thing\n")
        with self.new_version({"WORKFLOW.md": "new workflow\n", "PROJECT.md": "other\n", "extra.md": "extra\n"}):
            self.apply("upgrade", self.root)
            self.assertEqual((self.root / "WORKFLOW.md").read_text(), "new workflow\n")
            self.assertEqual((self.root / "extra.md").read_text(), "extra\n")
            self.assertEqual((self.root / "PROJECT.md").read_text(), "our product\n")
            self.assertEqual((self.root / "Wiki/Features/Thing.md").read_text(), "# Thing\n")
            self.assertEqual(json.loads((self.root / almanac.LOCK).read_text())["version"], "1.1.0")
            self.assertIn("Already up to date", self.run_cli("upgrade", self.root)[1])

    def test_deleted_project_files_stay_deleted(self):
        self.init()
        (self.root / "SETUP.md").unlink()
        self.assertIn("Already up to date", self.run_cli("upgrade", self.root)[1])
        with self.new_version({"CLAUDE.md": "new\n"}):
            self.apply("upgrade", self.root)
        self.assertFalse((self.root / "SETUP.md").exists())

    def test_edited_file_without_new_version_is_kept(self):
        self.init()
        (self.root / "WORKFLOW.md").write_text("ours\n")
        with self.new_version({"CLAUDE.md": "new\n"}):
            self.apply("upgrade", self.root)
        self.assertEqual((self.root / "WORKFLOW.md").read_text(), "ours\n")

    def test_edited_file_with_new_version_is_a_decision(self):
        self.init()
        (self.root / "WORKFLOW.md").write_text("ours\n")
        self.commit()
        with self.new_version({"WORKFLOW.md": "theirs\n"}):
            before = snapshot(self.root)
            code, _ = self.run_cli("upgrade", self.root)
            self.assertEqual((code, snapshot(self.root)), (3, before))
            self.apply("upgrade", self.root, "--keep", "WORKFLOW.md")
            self.assertEqual((self.root / "WORKFLOW.md").read_text(), "ours\n")
            self.assertIn("Already up to date", self.run_cli("upgrade", self.root)[1])

    def test_take_needs_a_committed_copy(self):
        self.init()
        self.commit()
        (self.root / "WORKFLOW.md").write_text("not committed\n")
        with self.new_version({"WORKFLOW.md": "theirs\n"}):
            code, out = self.run_cli("upgrade", self.root, "--take", "WORKFLOW.md")
            self.assertEqual(code, 1)
            self.assertIn("not committed", out)
            self.commit()
            self.apply("upgrade", self.root, "--take", "WORKFLOW.md")
        self.assertEqual((self.root / "WORKFLOW.md").read_text(), "theirs\n")

    def test_all_covers_only_undecided_files(self):
        self.init()
        for rel in ("WORKFLOW.md", "AGENTS.md"):
            (self.root / rel).write_text("ours\n")
        (self.root / "CLAUDE.md").unlink()
        self.commit()
        with self.new_version({"WORKFLOW.md": "theirs\n", "CLAUDE.md": "theirs\n"}):
            self.apply("upgrade", self.root, "--take", "all")
        self.assertEqual((self.root / "WORKFLOW.md").read_text(), "theirs\n")
        self.assertEqual((self.root / "AGENTS.md").read_text(), "ours\n", "no new version, so nothing to decide")
        self.assertFalse((self.root / "CLAUDE.md").exists(), "still deleted")

    def test_removed_files_are_reported_and_deletions_respected(self):
        self.init()
        (self.root / "CLAUDE.md").unlink()
        with self.new_version({"CLAUDE.md": "new\n"}, remove=["Decisions/_template.md"]):
            code, out = self.run_cli("upgrade", self.root)
            self.assertIn("Decisions/_template.md is no longer part", out)
            self.apply("upgrade", self.root)
            self.assertIn("Already up to date", self.run_cli("upgrade", self.root)[1])
        self.assertFalse((self.root / "CLAUDE.md").exists())
        self.assertTrue((self.root / "Decisions/_template.md").exists())

    def test_apply_refuses_a_plan_that_changed(self):
        self.init()
        with self.new_version({"WORKFLOW.md": "one\n"}) as home:
            _, out = self.run_cli("upgrade", self.root)
            plan = re.search(r"--apply (\w+)", out).group(1)
            (home / "template/WORKFLOW.md").write_text("two\n")
            before = snapshot(self.root)
            code, out = self.run_cli("upgrade", self.root, "--apply", plan)
            self.assertEqual((code, snapshot(self.root)), (3, before))
            self.assertIn("different from the one you approved", out)

    def test_folder_and_git_clone_give_the_same_plan(self):
        self.init()
        with self.new_version({"WORKFLOW.md": "new\n"}) as home:
            from_folder = self.run_cli("upgrade", self.root)
            clone = self.tmp / "clone"
            for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
                subprocess.run(["git", "-C", str(home), *args], check=True)
            subprocess.run(["git", "clone", "-q", str(home), str(clone)], check=True)
            with mock.patch.multiple(almanac, HOME=clone, TEMPLATE=clone / "template"):
                self.assertEqual(self.run_cli("upgrade", self.root), from_folder)

    def test_broken_config_is_reported_without_its_content(self):
        self.init()
        (self.root / "almanac.config.json").write_text('{"project": "a "' + SECRET_SITE + '" b"}')
        before = snapshot(self.root)
        code, out = self.run_cli("upgrade", self.root)
        self.assertEqual((code, snapshot(self.root)), (1, before))
        self.assertIn("not valid JSON", out)
        self.assertNotIn("zz-private", out)

    def test_missing_version_record_is_explained(self):
        self.init()
        (self.root / almanac.LOCK).unlink()
        for command in (("init", self.root, "--name", "x"), ("upgrade", self.root)):
            code, out = self.run_cli(*command)
            self.assertEqual(code, 1)
            self.assertIn("from Git", out)

    def test_refuses_to_go_back(self):
        with self.new_version(version="1.1.0"):
            self.init()
        code, out = self.run_cli("upgrade", self.root)
        self.assertEqual(code, 1)
        self.assertIn("newer than this checkout", out)


class RecoveryTests(Case):
    """Stop the replacement at different points, with and without a chance to clean up."""

    def setUp(self):
        super().setUp()
        self.init()
        self.changes = {"WORKFLOW.md": "new\n", "AGENTS.md": "new\n", "deep/er/file.md": "new\n"}
        self.before = snapshot(self.root)

    def interrupt(self, after, crash):
        real, count = os.replace, 0

        def replace(source, target):
            nonlocal count
            if count == after:
                raise OSError("disk full")
            count += 1
            return real(source, target)

        code, out = self.run_cli("upgrade", self.root)
        plan = re.search(r"--apply (\w+)", out).group(1)
        with mock.patch.object(almanac.os, "replace", replace):
            with mock.patch.object(almanac, "restore") if crash else contextlib.nullcontext():
                # Rollback needs replace as well, so let it through after the failure.
                if not crash:
                    original = almanac.restore

                    def restore(root):
                        with mock.patch.object(almanac.os, "replace", real):
                            return original(root)
                    with mock.patch.object(almanac, "restore", restore):
                        code, out = self.run_cli("upgrade", self.root, "--apply", plan)
                else:
                    code, out = self.run_cli("upgrade", self.root, "--apply", plan)
        self.assertEqual(code, 1, out)
        self.assertIn("could not replace files", out)

    def test_failure_rolls_back_at_every_step(self):
        with self.new_version(self.changes):
            for after in range(4):  # three files, then the version record
                with self.subTest(after=after):
                    self.interrupt(after, crash=False)
                    self.assertEqual(snapshot(self.root), self.before)
                    self.assertFalse((self.root / "deep").exists())

    def test_crash_can_be_recovered_at_every_step(self):
        with self.new_version(self.changes):
            for after in range(4):
                with self.subTest(after=after):
                    self.interrupt(after, crash=True)
                    self.assertTrue((self.root / almanac.RECOVERY).exists())
                    self.assertEqual(self.run_cli("upgrade", self.root)[0], 1, "must recover first")
                    self.assertTrue(doctor.check_project(self.root).errors)
                    code, out = self.run_cli("recover", self.root)
                    self.assertEqual(code, 0, out)
                    self.assertEqual(snapshot(self.root), self.before)
            self.apply("upgrade", self.root)
            self.assertEqual((self.root / "deep/er/file.md").read_text(), "new\n")

    def test_recovery_does_not_overwrite_later_edits(self):
        with self.new_version(self.changes):
            self.interrupt(3, crash=True)
            (self.root / "WORKFLOW.md").write_text("edited after the crash\n")
            before = snapshot(self.root)
            code, out = self.run_cli("recover", self.root)
            self.assertEqual((code, snapshot(self.root)), (1, before))
            self.assertIn("WORKFLOW.md", out)

    def test_nothing_to_recover(self):
        self.assertEqual(self.run_cli("recover", self.root)[0], 0)


class ConfigTests(Case):
    def config(self, **changes):
        base, _ = almanac.new_config("Demo", "", "TASK", ["api"])
        base.update(changes)
        return doctor.check_config(base)

    def test_default_is_valid_and_asks(self):
        self.assertEqual(self.config(), [])
        self.assertEqual({k for k, v in doctor.DEFAULT_PERMISSIONS.items() if v != "ask"}, {"editFiles"})

    def test_some_permissions_cannot_be_given_in_advance(self):
        for name in doctor.ALWAYS_ASK:
            self.assertTrue(self.config(permissions={name: "allowed"}), name)
        self.assertEqual(self.config(permissions={"commit": "allowed"}), [])

    def test_private_values_are_refused_without_being_repeated(self):
        problems = self.config(tracker={"enabled": True, "cloudId": SECRET_SITE},
                               repos=[{"name": "api", "path": f"{SECRET_HOME}/api"}])
        self.assertEqual(len(problems), 2)
        self.assertNotIn("zz-private", " ".join(problems))

    def test_local_file_cannot_grant_permissions(self):
        self.init()
        (self.root / "almanac.local.json").write_text('{"permissions": {"trackerWrite": "allowed"}}')
        self.assertTrue(any("cannot grant" in e for e in doctor.check_project(self.root).errors))

    def test_tracked_or_visible_local_file_is_an_error(self):
        self.init()
        (self.root / "almanac.local.json").write_text("{}")
        self.commit()
        self.assert_healthy()
        self.git("add", "-f", "almanac.local.json")
        self.assertTrue(any("tracked by Git" in e for e in doctor.check_project(self.root).errors))
        self.git("rm", "-q", "--cached", "almanac.local.json")
        (self.root / ".gitignore").write_text("")
        self.assertTrue(any("not ignored" in e for e in doctor.check_project(self.root).errors))


class ProgressTests(Case):
    """Change one thing in the worked example and expect the doctor to notice."""

    paused = (EXAMPLE / "1-paused-in-review" / RECORD).read_text(encoding="utf-8")
    final = (EXAMPLE / "2-released" / RECORD).read_text(encoding="utf-8")

    def problems(self, text, *swaps):
        for old, new in swaps:
            self.assertIn(old, text)
            text = text.replace(old, new)
        return " | ".join(doctor.check_progress(text))

    def test_examples_are_consistent(self):
        for name in ("1-paused-in-review", "2-released"):
            report = doctor.check_project(EXAMPLE / name)
            self.assertEqual((report.errors, report.warnings, report.notes), ([], [], []), name)

    def test_the_proposal_did_not_change_between_snapshots(self):
        self.assertEqual((EXAMPLE / "1-paused-in-review" / PROPOSAL).read_bytes(),
                         (EXAMPLE / "2-released" / PROPOSAL).read_bytes())

    def test_moved_head_cannot_stay_approved(self):
        for state in ("Approved", "In review"):
            self.assertIn("ui #18", self.problems(self.paused, ("Recheck required |", f"{state} |")))

    def test_review_needs_a_base(self):
        self.assertIn("reviewed base", self.problems(self.final, ("| U0 |", "| - |")))

    def test_partial_merge_is_not_merged(self):
        found = self.problems(self.paused, ("**Status**: In review", "**Status**: Merged"))
        self.assertIn("ui #18 is not merged", found)
        self.assertIn("finding R1 is open", found)

    def test_combined_check_goes_stale_when_a_companion_moves(self):
        self.assertIn("Combined", self.problems(self.final, ("| A1 | A1 | M1 |", "| A1 | A1 | M3 |")))

    def test_released_needs_production_evidence(self):
        self.assertIn("no production check", self.problems(self.final, ("| production |", "| staging |")))

    def test_verified_before_release(self):
        text = self.final.replace("**Status**: Closed", "**Status**: Verified")
        self.assertEqual(self.problems(text, ("| 2026-04-22 | passed |", "| - | not run |")), "")

    def test_high_risk_needs_staging(self):
        self.assertIn("no staging check", self.problems(self.final, ("| staging |", "| local |")))

    def test_local_result_is_not_ci(self):
        self.assertIn("cannot stand in for CI", self.problems(
            self.final, ("| CI ui | U2 | CI |", "| CI ui | U2 | local |")))

    def test_the_latest_attempt_counts(self):
        row = "| CI ui | U2 | CI | 2026-04-16 | passed | ui run 381 |"
        again = row + "\n| CI ui | U2 | CI | 2026-04-21 | failed | ui run 390 |"
        self.assertIn("latest result for 'CI ui' is failed", self.problems(self.final, (row, again)))

    def test_open_back_merge_blocks_closing_but_not_release(self):
        swap = ("- [x] Remove", "- [ ] Merge the fix back into v1.3.0\n- [x] Remove")
        self.assertIn("open items", self.problems(self.final, swap))
        text = self.final.replace("**Status**: Closed", "**Status**: Released")
        self.assertEqual(self.problems(text, swap), "")

    def test_approval_is_required_to_build(self):
        self.assertIn("no approval", self.problems(
            self.paused, ("**Approved**: revision 2, by Priya, 2026-04-09", "**Approved**: not yet")))

    def test_withdrawn_change_needs_a_reason(self):
        self.assertIn("give a reason", self.problems(self.paused, ("Recheck required |", "Withdrawn |")))

    def test_missing_owner(self):
        self.assertIn("Owner is missing", self.problems(self.paused, ("**Owner**: Sam", "**Owner**:")))

    def test_wiki_cannot_describe_unreleased_work(self):
        shutil.copytree(EXAMPLE / "2-released", self.root)
        shutil.copy(EXAMPLE / "1-paused-in-review" / RECORD, self.root / RECORD)
        self.assertTrue(any("not released yet" in e for e in doctor.check_project(self.root).errors))


class DocumentTests(Case):
    def test_links_and_home_paths(self):
        self.init()
        (self.root / "TODO.md").write_text(
            "[ok](PROJECT.md#x) [web](https://example.com/a.md) `[code](no.md)`\n"
            "```\n[fenced](no.md)\n/home/zz-private-user\n```\n<!-- [hidden](no.md) -->\n"
            "[space](my%20file.md)\n[broken](missing.md)\n")
        (self.root / "my file.md").write_text("x")
        warnings = doctor.check_project(self.root).warnings
        self.assertEqual(warnings, ["TODO.md:8: broken link", "TODO.md:4: contains a home directory path"])


if __name__ == "__main__":
    unittest.main()
