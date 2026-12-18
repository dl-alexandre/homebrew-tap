#!/usr/bin/env python3
"""Build released entry points and exercise credential-free CLI behavior."""
import argparse
import csv
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def tools():
    for formula in sorted((ROOT / "Formula").glob("*.rb")):
        repo = re.search(r'homepage "https://github.com/[^/]+/([^"]+)"', formula.read_text())[1]
        folder = ROOT / "Tools" / repo
        if not (folder / "go.mod").exists():
            raise SystemExit(f"Initialize submodule {folder} before running checks")
        name = re.search(r'bin.install "([^"]+)"', formula.read_text())[1]
        config = next(folder.glob(".goreleaser.y*")).read_text()
        target = re.search(r'^\s+main:\s+(\S+)', config, re.M)[1]
        yield name, folder, target


def build(folder, target, exe):
    env = {**os.environ, "GOWORK": "off"}
    package = "github.com/dl-alexandre/cli-tools/command"
    query = ('{{if eq .ImportPath "' + package + '"}}'
             '{{if and .Module (not .Module.Replace)}}{{.Module.Version}}{{end}}{{end}}')
    version = subprocess.check_output(
        ["go", "list", "-mod=readonly", "-deps", "-f", query, target],
        env=env, cwd=folder, text=True).strip()
    if not version:
        raise ValueError(f"{target} must use a published version of {package} without a replace directive")
    subprocess.run(["go", "build", "-p", "2", "-mod=readonly", "-o", exe, target],
                   env=env, cwd=folder, check=True)


def check(exe, home):
    name = exe.name
    env = {"HOME": str(home), "PATH": os.defpath, "XDG_CONFIG_HOME": str(home / "config"),
           "XDG_CACHE_HOME": str(home / "cache"), "NO_COLOR": "1", "CI": "true",
           "HTTPS_PROXY": "http://127.0.0.1:1", "HTTP_PROXY": "http://127.0.0.1:1"}

    def run(*args, success=True):
        result = subprocess.run([exe, *args], env=env, cwd=home, text=True,
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        if (result.returncode == 0) != success or "panic:" in result.stderr:
            raise ValueError(f"{args} exited {result.returncode}: {result.stderr[:350]}")
        return result

    if not run("--help").stdout.strip():
        raise ValueError("empty help")
    version = run("version").stdout.strip()
    if not version or run("--version").stdout.strip() != version:
        raise ValueError("inconsistent version output")
    schema = json.loads(run("schema").stdout)
    if schema["name"] != name or schema["schema_version"] != 1:
        raise ValueError("wrong schema identity")
    paths = [c["path"] for c in schema["commands"]]
    required = {"version", "doctor", "auth status", "schema", "completion", "check-update"}
    if required.difference(paths) or len(paths) != len(set(paths)):
        raise ValueError(f"missing or duplicate commands: {required.difference(paths)}")
    if name != "cli-template" and {"list", "get", "search"}.issubset(paths):
        raise ValueError("generic template commands still registered")
    status = json.loads(run("--no-input", "doctor", "--offline").stdout)
    if status["name"] != name or status["verified_online"]:
        raise ValueError("invalid offline diagnostics")
    auth = json.loads(run("auth", "status", "--offline").stdout)
    if auth["verified_online"] or auth["name"] != name:
        raise ValueError("invalid offline auth report")
    if run("--quiet", "--version").stdout:
        raise ValueError("unexpected output in quiet mode")
    if json.loads(run("--output", "json", "version").stdout)["name"] != name:
        raise ValueError("invalid JSON version")
    bad = run("--output", "json", "--invalid-fleet-flag", success=False)
    if bad.stdout or json.loads(bad.stderr)["error"]["code"] != "usage":
        raise ValueError("invalid machine error")
    script = run("completion", "bash").stdout
    subprocess.run(["bash", "--noprofile", "--norc", "-c", 'source /dev/stdin && complete -p "$1" >/dev/null', "bash", name],
                   env=env, input=script, text=True, check=True)
    for shell in ["zsh", "fish", "powershell"]:
        if not any(line and not line.startswith("#") for line in run("completion", shell).stdout.splitlines()):
            raise ValueError(f"empty {shell} completions")
    csv_version = run("--output", "csv", "version").stdout
    if list(csv.DictReader(csv_version.splitlines())) != [{"name": name, "version": schema["version"]}]:
        raise ValueError("wrong version record")
    if name in ("ups", "cli-template"):
        for args in (["list"], ["get", "demo"], ["search", "demo"]):
            run(*args, success=False)
    if name == "ups":
        missing = run("--output", "json", "track", "demo", success=False)
        if missing.stdout or not json.loads(missing.stderr)["error"]["hint"]:
            raise ValueError("missing credentials should return a structured error")
        preview = json.loads(run("--dry-run", "ship", "--from", "90210", "--to", "10001",
                                 "--weight", "5", "--create").stdout)
        if preview["executed"] or not preview["dry_run"]:
            raise ValueError("expected offline shipment preview")
    if name == "gdrv":
        invalid = run("--json", "--invalid-fleet-flag", success=False)
        if invalid.stdout or not json.loads(invalid.stderr)["errors"]:
            raise ValueError("JSON parse error leaked to stdout")
    return len(paths)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, help="Retain binaries here for skill generation")
    parser.add_argument("--only", nargs="+", help="Only test specified binary names")
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        out = (opts.bin_dir or Path(tmp)).resolve()
        out.mkdir(exist_ok=True, parents=True)
        failed = []
        modules = list(tools())
        names = [item[0] for item in modules]
        if opts.only and set(opts.only).difference(names):
            parser.error("unknown binaries: " + ", ".join(sorted(set(opts.only).difference(names))))
        for name, folder, target in modules:
            if opts.only and name not in opts.only:
                continue
            exe = out / name
            try:
                build(folder, target, exe)
                with tempfile.TemporaryDirectory() as home:
                    count = check(exe, Path(home))
                print(f"PASS {name}: {count} commands", flush=True)
            except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
                failed.append(name)
                print(f"FAIL {name}: {error}", flush=True)
        if failed:
            raise SystemExit("Failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
