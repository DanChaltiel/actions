"""Exercise the actual inline action steps with real R and local Git remotes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


ACTION = Path(__file__).resolve().parents[1] / "action.yaml"
STEPS = {
    step["name"]: step["run"]
    for step in yaml.safe_load(ACTION.read_text(encoding="utf-8"))["runs"]["steps"]
    if "run" in step
}
REPO = "example/my.pkg"
INITIAL = "0.1.0.9000"
NEXT = "0.1.0.9001"


def run(*args, cwd=None, env=None, check=True):
    return subprocess.run(
        args, cwd=cwd, env=env, check=check, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )


class Fixture:
    def __init__(self, path, readme=None, branch="trunk"):
        self.path = Path(path)
        self.remote = self.path / "origin.git"
        self.work = self.path / "work"
        self.work.mkdir()
        self.branch = branch
        self.git("init", "--initial-branch=" + branch)
        run("git", "init", "--bare", "--initial-branch=" + branch, str(self.remote))
        self.git("config", "user.name", "Integration Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.autocrlf", "false")
        self.git("remote", "add", "origin", str(self.remote))
        self.description = self.work / "DESCRIPTION"
        self.description.write_text(
            "Package: example\nVersion: " + INITIAL + "\n"
            "Title: Example\nDescription: Example package.\n"
            "License: MIT\n", encoding="utf-8",
        )
        self.readme = self.work / "README.md"
        if readme is not None:
            self.readme.write_bytes(readme)
        self.git("add", ".")
        self.git("commit", "-m", "Initial commit")
        self.git("push", "origin", branch)
        self.initial_sha = self.git("rev-parse", "HEAD").stdout.strip()

    def git(self, *args, check=True):
        return run("git", *args, cwd=self.work, check=check)

    def remote_git(self, *args, check=True):
        return run("git", "--git-dir", str(self.remote), *args, check=check)

    def remote_sha(self):
        return self.remote_git("rev-parse", "refs/heads/" + self.branch).stdout.strip()

    def step(self, name, env, check=True):
        output = self.path / "output"
        envfile = self.path / "env"
        output.write_text("", encoding="utf-8")
        envfile.write_text("", encoding="utf-8")
        env = dict(os.environ, GITHUB_OUTPUT=str(output), GITHUB_ENV=str(envfile), **env)
        script = self.path / ("step.R" if name in (
            "Increment dev version", "Update README version") else "step.sh")
        script.write_text(STEPS[name], encoding="utf-8")
        cmd = ("Rscript", "--vanilla") if script.suffix == ".R" else ("bash", "-eo", "pipefail")
        result = run(*cmd, str(script), cwd=self.work, env=env, check=False)
        if check and result.returncode:
            raise AssertionError(name + " failed:\n" + result.stdout)
        values = dict(line.split("=", 1) for line in output.read_text().splitlines())
        exported = dict(line.split("=", 1) for line in envfile.read_text().splitlines())
        return result, values, exported

    def prepare(self, tag="false", readme="false"):
        env = dict(CREATE_TAG=tag, UPDATE_README=readme, GITHUB_REPOSITORY=REPO)
        _, preflight, _ = self.step("Validate inputs and repository", env)
        env.update(SKIP_BUMP=preflight["skip"], BRANCH=preflight["branch"],
                   EXPECTED_SHA=preflight["sha"])
        _, version, exported = self.step("Increment dev version", env)
        env.update(exported)
        if preflight["skip"] == "false" and readme == "true":
            self.step("Update README version", env)
        return env, version["version"]

    def bump(self, tag="false", readme="false"):
        env, version = self.prepare(tag, readme)
        _, published, _ = self.step("Commit and publish version", env)
        return dict(version=version, **published)


class TestBump(unittest.TestCase):
    def fixture(self, readme=None, branch="trunk"):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Fixture(directory.name, readme, branch)

    def assert_rejected(self, fixture, tag="false", readme="false", message=None):
        result, _, _ = fixture.step(
            "Validate inputs and repository",
            dict(CREATE_TAG=tag, UPDATE_README=readme),
            check=False,
        )
        self.assertNotEqual(result.returncode, 0, result.stdout)
        if message:
            self.assertIn(message, result.stdout)

    def test_tag_readme_and_noop(self):
        old = (
            'pak::pak("example/my.pkg", upgrade = "never")\r\n'
            'remotes::install_github(\'example/my.pkg@v0.1.0.9000\')\n'
            '"example/my.pkg@main" "example/my.pkg@abc123"\r\n'
            '"example/myXpkg" "example/my.pkg-extra"\n'
            '"example/my.pkg" "example/my.pkg"\r\n'
            'Café'
        ).encode("utf-8")
        f = self.fixture(old, branch="release/trunk")
        f.git("tag", "local-only")
        published = f.bump("true", "true")
        self.assertEqual(published["version"], NEXT)
        self.assertEqual(published["bumped"], "true")
        self.assertEqual(published["sha"], f.remote_sha())
        self.assertEqual(f.remote_git("tag").stdout.splitlines(), ["v" + NEXT])
        self.assertEqual(f.remote_git("rev-parse", "v" + NEXT).stdout.strip(), published["sha"])
        expected = old.replace(b'"example/my.pkg"', b'"example/my.pkg@v0.1.0.9001"')
        expected = expected.replace(b"'example/my.pkg@v0.1.0.9000'", b"'example/my.pkg@v0.1.0.9001'")
        self.assertEqual(f.readme.read_bytes(), expected)
        self.assertEqual(f.git("status", "--porcelain").stdout, "")
        self.assertEqual(f.bump("true", "true"), dict(published, bumped="false"))

    def test_no_readme_no_tag_and_next_real_commit(self):
        f = self.fixture()
        published = f.bump()
        self.assertEqual(published["version"], NEXT)
        self.assertEqual(published["sha"], f.remote_sha())
        self.assertFalse(f.readme.exists())
        self.assertEqual(f.remote_git("tag").stdout, "")
        self.assertEqual(f.bump(), dict(published, bumped="false"))
        (f.work / "source.R").write_text("x = 1\n")
        f.git("add", "source.R")
        f.git("commit", "-m", "Real change")
        f.git("push", "origin", f.branch)
        self.assertEqual(f.bump()["version"], "0.1.0.9002")

    def test_v3_bump_messages(self):
        for subject in ("Update dev version (Github Actions)",
                        "Update dev version to v0.1.0.9000 (Github Actions)"):
            with self.subTest(subject=subject):
                f = self.fixture()
                f.git("-c", "user.name=github-actions[bot]", "commit",
                      "--allow-empty", "-m", subject, "-m", "[skip ci]")
                f.git("push", "origin", f.branch)
                self.assertEqual(f.bump(), {
                    "version": INITIAL, "sha": f.remote_sha(), "bumped": "false",
                })

    def test_readme_no_match_and_disabled(self):
        for enabled in ("true", "false"):
            f = self.fixture(b'"other/repo"')
            f.bump("true", enabled)
            self.assertEqual(f.readme.read_bytes(), b'"other/repo"')
            self.assertEqual(f.git("diff", "--name-only", "HEAD^", "HEAD").stdout.strip(), "DESCRIPTION")

    def test_invalid_inputs_and_missing_readme(self):
        f = self.fixture()
        self.assert_rejected(f, tag="yes", message="create-tag must")
        self.assert_rejected(f, readme="yes", message="update-readme must")
        self.assert_rejected(f, readme="true", message="requires create-tag")
        self.assert_rejected(f, "true", "true", message="README.md")
        self.assertEqual(f.remote_sha(), f.initial_sha)
        self.assertEqual(f.git("status", "--porcelain").stdout, "")

    def test_dirty_and_wrong_branch(self):
        f = self.fixture()
        f.description.write_text(f.description.read_text() + "Note: dirty\n")
        self.assert_rejected(f, message="must be clean")
        f.git("add", "DESCRIPTION")
        self.assert_rejected(f, message="must be clean")
        f.git("reset", "--hard", "HEAD")
        extra = f.work / "extra"
        extra.touch()
        self.assert_rejected(f, message="must be clean")
        extra.unlink()
        f.git("checkout", "-b", "other")
        self.assert_rejected(f, message="Expected default branch")
        f.git("checkout", "--detach")
        self.assert_rejected(f, message="detached HEAD")

    def test_stale_checkout_and_late_advance(self):
        f = self.fixture()
        env, _ = f.prepare()
        other = f.path / "other"
        run("git", "clone", str(f.remote), str(other))
        run("git", "-c", "user.name=Other", "-c", "user.email=other@example.invalid",
            "commit", "--allow-empty", "-m", "Concurrent commit", cwd=other)
        run("git", "push", "origin", f.branch, cwd=other)
        current = f.remote_sha()
        result, _, _ = f.step("Commit and publish version", env, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Branch advanced", result.stdout)
        self.assertEqual(f.remote_sha(), current)
        f.git("reset", "--hard", "HEAD")
        self.assert_rejected(f, message="does not match origin HEAD")

    def test_conflicting_remote_tag_is_atomic(self):
        f = self.fixture()
        f.remote_git("tag", "v" + NEXT, f.initial_sha)
        env, _ = f.prepare("true")
        result, _, _ = f.step("Commit and publish version", env, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(f.remote_sha(), f.initial_sha)
        self.assertEqual(f.remote_git("rev-parse", "v" + NEXT).stdout.strip(), f.initial_sha)


if __name__ == "__main__":
    unittest.main(verbosity=2)
