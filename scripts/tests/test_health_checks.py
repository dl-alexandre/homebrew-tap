#!/usr/bin/env python3
"""Exercise health reports with isolated repositories and mocked GitHub responses."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1]


class HealthChecksTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "scripts").mkdir()
        for name in ("check-ci-health.sh", "check-releases.sh", "refresh-dependencies.sh",
                     "check-scoop-parity.sh"):
            shutil.copy2(SCRIPTS / name, self.root / "scripts" / name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(["git", "-C", str(self.root), "remote", "add", "origin",
                        "git@github.com:dl-alexandre/homebrew-tap.git"], check=True)
        (self.root / ".gitmodules").write_text(
            '[submodule "tool"]\n\tpath = Tools/tool\n'
            '\turl = https://github.com/dl-alexandre/tool.git\n')
        self.bin = self.root / "bin"
        self.bin.mkdir()
        gh = self.bin / "gh"
        gh.write_text('''#!/usr/bin/env python3
import json, os, sys
is_runs_api = sys.argv[1:3] == ["api", "--method"]
repo = sys.argv[4][len("repos/"):-len("/actions/runs")] if is_runs_api else sys.argv[sys.argv.index("--repo") + 1]
data = json.loads(os.environ["GH_RESPONSES"]).get(repo, [])
if data == "error":
    print("HTTP 401: Bad credentials", file=sys.stderr)
    sys.exit(1)
print(json.dumps({"workflow_runs": data} if is_runs_api else data))
''')
        gh.chmod(0o755)

    def run_check(self, name, responses):
        env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                   GH_RESPONSES=json.dumps(responses))
        return subprocess.run(["bash", str(self.root / "scripts" / name)],
                              env=env, text=True, capture_output=True)

    def test_parent_workflow_failure_is_included(self):
        result = self.run_check("check-ci-health.sh", {
            "dl-alexandre/homebrew-tap": [self.workflow_run("failure")]})
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("homebrew-tap", result.stdout)
        self.assertIn("https://github.com/example/run/1", result.stdout)

    def test_ci_lookup_failure_is_not_reported_as_clean(self):
        result = self.run_check("check-ci-health.sh", {"dl-alexandre/tool": "error"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("unable to fetch workflow runs", result.stderr)
        self.assertNotIn("No failures detected", result.stdout)

    def test_timeout_is_an_actionable_failure(self):
        result = self.run_check("check-ci-health.sh", {
            "dl-alexandre/tool": [self.workflow_run("timed_out")]})
        self.assertEqual(result.returncode, 1)
        self.assertIn("timed_out", result.stdout)

    def test_new_success_supersedes_historical_failure(self):
        old = self.workflow_run("failure")
        old["created_at"] = "2026-11-08T00:00:00Z"
        result = self.run_check("check-ci-health.sh", {
            "dl-alexandre/tool": [old, self.workflow_run("success")]})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_only_dependabot_startup_failures_count_for_auto_merge(self):
        run = self.workflow_run("startup_failure")
        run.update(path=".github/workflows/dependabot-auto-merge.yml", event="pull_request_target")
        for actor, expected in (("maintainer", 0), ("dependabot[bot]", 1)):
            with self.subTest(actor=actor):
                run["actor"] = {"login": actor}
                result = self.run_check("check-ci-health.sh", {"dl-alexandre/tool": [run]})
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)

    def test_fleet_health_does_not_report_its_own_failure(self):
        run = self.workflow_run("failure")
        run["path"] = ".github/workflows/fleet-health.yml"
        result = self.run_check("check-ci-health.sh", {"dl-alexandre/homebrew-tap": [run]})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_release_lookup_failure_is_not_no_releases(self):
        result = self.run_check("check-releases.sh", {"dl-alexandre/tool": "error"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("unable to fetch releases", result.stderr)
        self.assertNotIn("no releases", result.stdout)

    def test_empty_release_list_is_valid(self):
        result = self.run_check("check-releases.sh", {})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no releases", result.stdout)

    def setup_scoop_parity_fixture(self, formula_version="1.2.3", scoop_version="1.2.3",
                                   add_manifest=True):
        formula_dir = self.root / "Formula"
        formula_dir.mkdir()
        (formula_dir / "tool.rb").write_text(
            'class Tool < Formula\n'
            '  homepage "https://github.com/dl-alexandre/tool"\n'
            f'  version "{formula_version}"\n'
            'end\n'
        )
        bucket = self.root / "scoop-bucket" / "bucket"
        bucket.mkdir(parents=True)
        if add_manifest:
            (bucket / "tool.json").write_text(json.dumps({
                "version": scoop_version,
                "homepage": "https://github.com/dl-alexandre/tool",
            }))

    def test_scoop_parity_accepts_matching_versions(self):
        self.setup_scoop_parity_fixture()
        result = self.run_check("check-scoop-parity.sh", {})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("tool.json matches tool.rb at 1.2.3", result.stdout)

    def test_scoop_parity_rejects_version_mismatch(self):
        self.setup_scoop_parity_fixture(scoop_version="1.2.2")
        result = self.run_check("check-scoop-parity.sh", {})
        self.assertEqual(result.returncode, 1)
        self.assertIn("tool.json version 1.2.2 does not match tool.rb version 1.2.3",
                      result.stdout)

    def test_scoop_parity_rejects_missing_manifest(self):
        self.setup_scoop_parity_fixture(add_manifest=False)
        result = self.run_check("check-scoop-parity.sh", {})
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected one Scoop manifest", result.stdout)

    def test_homebrew_only_agweather_still_requires_a_formula(self):
        self.setup_scoop_parity_fixture(add_manifest=False)
        formula = self.root / "Formula" / "tool.rb"
        for path in (self.root / ".gitmodules", formula):
            path.write_text(path.read_text().replace("dl-alexandre/tool", "dl-alexandre/agweather-cli"))
        formula.write_text(formula.read_text().replace(
            'version "1.2.3"', 'url "https://github.com/dl-alexandre/agweather-cli/releases/download/v1.2.3/agweather-linux-arm64.tar.gz"'))
        result = self.run_check("check-scoop-parity.sh", {})
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Homebrew only", result.stdout)
        formula.unlink()
        result = self.run_check("check-scoop-parity.sh", {})
        self.assertEqual(result.returncode, 1)
        self.assertIn("expected one formula", result.stdout)

    def test_dependency_failure_stops_that_module_and_checks_the_next(self):
        normalizer = self.root / "scripts" / "normalize-go-workflows.sh"
        normalizer.write_text("#!/usr/bin/env bash\nexit 0\n")
        normalizer.chmod(0o755)
        for name in ("bad", "good"):
            directory = self.root / name
            directory.mkdir()
            (directory / "go.mod").write_text("module example.com/" + name + "\n")
        go = self.bin / "go"
        go.write_text('''#!/usr/bin/env bash
printf '%s %s\\n' "${PWD##*/}" "$*" >> "$GO_CALLS"
if [[ "$PWD" == */bad && "$1" == "get" ]]; then exit 42; fi
''')
        go.chmod(0o755)
        calls = self.root / "go-calls"
        env = dict(os.environ, PATH=str(self.bin) + os.pathsep + os.environ["PATH"],
                   GO_CALLS=str(calls))
        result = subprocess.run(["bash", str(self.root / "scripts/refresh-dependencies.sh")],
                                env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(calls.read_text().splitlines(), [
            "bad get -u -t ./...", "good get -u -t ./...",
            "good mod tidy", "good test ./..."])

    def run_formula_update(self, release_behaviour, version_source='version "1.0.0"'):
        stub = self.root / "rubylib"
        stub.mkdir()
        (stub / "octokit.rb").write_text(
            "module Octokit\n  class Client\n    def initialize(**); end\n"
            "    def latest_release(repo)\n" + release_behaviour + "\n    end\n  end\nend\n")
        formulas = self.root / "Formula"
        formulas.mkdir()
        (formulas / "tool.rb").write_text(
            'class Tool < Formula\n  homepage "https://github.com/dl-alexandre/tool"\n'
            f'  {version_source}\nend\n')
        output = self.root / "github-output"
        env = dict(os.environ, FORMULA_DIR=str(formulas), GITHUB_OUTPUT=str(output),
                   GITHUB_TOKEN="test")
        result = subprocess.run(["ruby", "-I", str(stub), str(SCRIPTS / "update-formulas.rb")],
                                env=env, text=True, capture_output=True, cwd=self.root)
        return result, output.read_text()

    def test_formula_lookup_failure_is_not_reported_as_up_to_date(self):
        result, output = self.run_formula_update('      raise "401 - Bad credentials"')
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertNotIn("All formulas are up to date", result.stdout)
        self.assertIn("Formula update lookups failed", result.stderr)
        self.assertIn("pr_created=false", output)

    def test_formula_already_current_succeeds(self):
        result, output = self.run_formula_update(
            '      Struct.new(:tag_name).new("v1.0.0")')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("All formulas are up to date", result.stdout)
        self.assertIn("pr_created=false", output)

    def test_formula_uses_version_from_release_url(self):
        result, output = self.run_formula_update(
            '      Struct.new(:tag_name).new("v1.0.0")',
            'url "https://github.com/dl-alexandre/tool/releases/download/v1.0.0/tool-linux-arm64.tar.gz"')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("tool is up to date (1.0.0)", result.stdout)
        self.assertIn("pr_created=false", output)

    @staticmethod
    def workflow_run(conclusion):
        return dict(name="CI", path=".github/workflows/ci.yml", conclusion=conclusion,
                    event="push", created_at="2026-11-09T00:00:00Z",
                    html_url="https://github.com/example/run/1")


if __name__ == "__main__":
    unittest.main()
