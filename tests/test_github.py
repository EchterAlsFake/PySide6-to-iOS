"""Test the handoff from a local app to the GitHub runner without network access."""

import hashlib
import io
import json
import subprocess
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from toolchain import github, project


class GithubTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name).resolve()
        (self.repo / ".git").mkdir()
        self.root = self.repo / "apps" / "My App"
        with redirect_stdout(io.StringIO()):
            project.initialize(self.root, github=True)
        self.app = project.Project(self.root)

    def test_subfolder_workflow_calls_the_right_project(self):
        contents = (self.repo / github.WORKFLOW).read_text()
        self.assertIn('project: "apps/My App"', contents)
        self.assertIn("simulator: ${{ inputs.simulator }}", contents)
        self.assertFalse((self.root / ".github").exists())

    def test_no_workflow_expression_or_symlink_escape(self):
        with self.assertRaisesRegex(ValueError, "folder name"):
            github.workflow(self.repo / "${{ github.token }}")
        workflow = self.repo / github.WORKFLOW
        workflow.unlink()
        workflow.symlink_to(self.root / "main.py")
        with self.assertRaisesRegex(ValueError, "symbolic links"):
            github.workflow(self.root)

    def test_older_workflow_needs_an_upgrade_only_for_preview(self):
        (self.repo / github.WORKFLOW).write_text("on: workflow_dispatch")
        with self.assertRaisesRegex(ValueError, "no simulator input"):
            github.pushed_branch(self.app, True)

    def test_untracked_modified_and_unpushed_inputs_stop_before_dispatch(self):
        files = [p.relative_to(self.repo).as_posix() for p in self.repo.rglob("*") if p.is_file()]
        main = "apps/My App/main.py"
        for tracked, dirty, remote, hint in (
            ([p for p in files if p != main], "", "sha", main),
            (files, main, "sha", main),
            (files, "", "other", "commits differ"),
            (files, "", "sha", None),
        ):
            responses = [
                "git@github.com:example/my-app.git",
                "main",
                "sha",
                "\0".join(tracked),
                dirty,
                remote,
            ]
            with (
                self.subTest(hint=hint),
                patch("shutil.which", return_value="/bin/gh"),
                patch.object(github, "run", side_effect=responses) as run,
            ):
                if hint:
                    with self.assertRaisesRegex(ValueError, hint):
                        github.pushed_branch(self.app, False)
                else:
                    self.assertEqual(
                        github.pushed_branch(self.app, False), ("example/my-app", "main", "sha")
                    )
                self.assertFalse(any("workflow" in call.args for call in run.call_args_list))

    def test_simulator_waits_for_exact_run_and_downloads_screen(self):
        url = "https://github.com/example/my-app/actions/runs/123"
        responses = [
            url,
            json.dumps({"headSha": "sha", "status": "queued"}),
            json.dumps({"headSha": "sha", "status": "completed", "conclusion": "success"}),
            "",
        ]
        with (
            patch.object(github, "pushed_branch", return_value=("example/my-app", "main", "sha")),
            patch.object(github, "run", side_effect=responses) as run,
            patch.object(github, "check_download") as check,
            patch("time.sleep"),
            redirect_stdout(io.StringIO()),
        ):
            github.dispatch(self.app, True)
            self.assertEqual(json.loads(run.call_args_list[0].kwargs["stdin"]), {"simulator": "true"})
            self.assertIn("123", run.call_args.args)
            self.assertIn("simulator-check", run.call_args.args)
            check.assert_called_once_with(self.root / "dist/github/123", self.app, True)

    def test_no_download_on_failed_or_wrong_commit(self):
        for sha, hint in (("other", "branch changed"), ("sha", "--log-failed")):
            responses = [
                "https://github.com/example/my-app/actions/runs/123",
                json.dumps({"headSha": sha, "status": "completed", "conclusion": "failure"}),
            ]
            with (
                patch.object(github, "pushed_branch", return_value=("example/my-app", "main", "sha")),
                patch.object(github, "run", side_effect=responses),
                redirect_stdout(io.StringIO()),
                self.assertRaisesRegex(ValueError, hint),
            ):
                github.dispatch(self.app, False)
            self.assertFalse((self.root / "dist").exists())

    def test_download_verifies_checksum_and_manifest(self):
        dist = self.root / "dist"
        dist.mkdir()
        ipa = dist / "MyApp.ipa"
        with zipfile.ZipFile(ipa, "w") as archive:
            archive.writestr("Payload/MyApp.app/Info.plist", b"test")
        checksum = ipa.with_suffix(".ipa.sha256")
        checksum.write_text("bad")
        with self.assertRaisesRegex(ValueError, "Checksum mismatch"):
            github.check_download(self.root, self.app, False)
        checksum.write_text(hashlib.sha256(ipa.read_bytes()).hexdigest() + "  MyApp.ipa\n")
        manifest = dist / "dependencies.json"
        manifest.write_text(json.dumps({"bundle": "other", "files": {}}))
        with self.assertRaisesRegex(ValueError, "bundle ID"):
            github.check_download(self.root, self.app, False)
        manifest.write_text(json.dumps({"bundle": self.app.bundle, "files": {"missing.py": ""}}))
        with self.assertRaisesRegex(ValueError, "missing.py"):
            github.check_download(self.root, self.app, False)

    def test_existing_generated_workflow_for_another_app_is_not_dispatched(self):
        other = self.repo / "apps" / "Other App"
        _, template = github.workflow(other)
        (self.repo / github.WORKFLOW).write_text(template)
        with self.assertRaisesRegex(ValueError, "another app"):
            github.pushed_branch(self.app, True)

    def test_first_push_retries_a_missing_workflow_but_not_an_uncertain_dispatch(self):
        command = ["gh", "workflow", "run", "iphone.yml"]
        lookup = subprocess.CompletedProcess(
            command, 1, "", "HTTP 404: workflow iphone.yml not found on the default branch"
        )
        success = subprocess.CompletedProcess(command, 0, "url", "")
        failure = subprocess.CompletedProcess(command, 1, "", "timeout")
        with (
            patch("subprocess.run", side_effect=[lookup, success, failure]) as run,
            patch("time.sleep"),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(github.run(self.repo, *command, error="dispatch"), "url")
            with self.assertRaisesRegex(ValueError, "timeout"):
                github.run(self.repo, *command, error="dispatch")
            self.assertEqual(run.call_count, 3)
