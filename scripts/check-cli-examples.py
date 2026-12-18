#!/usr/bin/env python3
"""Check shell examples against CLI schemas without executing their contents."""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def commands(text, name):
    fence = None
    buffer = ""
    for number, line in enumerate(text.splitlines(), 1):
        if line.endswith("\\"):
            buffer += line[:-1] + " "
            continue
        line, buffer = buffer + line, ""
        line = line.strip()
        if line.startswith("```"):
            fence = line[3:].strip() if fence is None else None
            continue
        if fence not in ("sh", "bash", "shell", "zsh", "console", ""):
            continue
        if line.startswith("$ "):
            line = line[2:]
        if not line.startswith(name + " ") or "<TAB>" in line:
            continue
        lexer = shlex.shlex(line, posix=True, punctuation_chars="|;&")
        lexer.whitespace_split = True
        tokens = []
        try:
            for token in lexer:
                if token in ("|", "||", ";", "&&", "&", ">", ">>", "2>", "2>>"):
                    break
                tokens.append(token)
        except ValueError:  # Multiline string or shell fragment.
            continue
        if len(tokens) > 1:
            yield number, tokens[1:]


def validate(schema, args):
    nodes = {c["path"]: c for c in schema["commands"]}
    path = ""
    flags = {f["name"]: f for f in schema.get("flags", [])}
    positional = False
    tokens = iter(args)
    for token in tokens:
        if token in ("--", "-h", "--help"):
            break
        if token.startswith("--"):
            key, equal, _ = token[2:].partition("=")
            if key not in flags:
                return f"unknown flag --{key} for {path or schema['name']}"
            if not equal and flags[key]["type"] not in ("bool", "kong.helpFlag"):
                if next(tokens, None) is None:
                    return f"missing value for --{key}"
            continue
        if token.startswith("-") and not positional:
            break  # Native short options may consume the next token.
        if positional:
            continue
        candidate = (path + " " + token).strip()
        if candidate not in nodes:
            match = next((c for c in nodes.values()
                          if c["path"].rpartition(" ")[0] == path and token in c.get("aliases", [])), None)
            if match:
                candidate = match["path"]
            elif path and nodes[path].get("arguments"):
                positional = True
                continue
            elif token.startswith(("$", "<", "[", "{", "...")):
                break
            else:
                return f"unknown command or argument {candidate!r}"
        path = candidate
        for f in nodes[path].get("flags", []):
            for key in [f["name"], *f.get("aliases", [])]:
                flags[key] = f


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, required=True)
    args = parser.parse_args()
    checked = errors = 0
    for formula in sorted((ROOT / "Formula").glob("*.rb")):
        text = formula.read_text()
        name = re.search(r'bin.install "([^"]+)"', text)[1]
        repo = re.search(r'homepage "https://github.com/[^/]+/([^"]+)"', text)[1]
        binary = args.bin_dir.resolve() / name
        if not binary.exists():
            print(f"Missing binary {name}", file=sys.stderr)
            errors += 1
            continue
        schema = json.loads(subprocess.check_output([binary, "schema"], timeout=20))
        readme = (ROOT / "Tools" / repo / "README.md").read_text()
        if name != "cli-template" and "dl-alexandre/cli-template" in readme:
            print(f"{repo}: remove leftover template references")
            errors += 1
        for line, tokens in commands(readme, name):
            checked += 1
            issue = validate(schema, tokens)
            if issue:
                print(f"{repo}/README.md:{line}: {issue}")
                errors += 1
    print(f"Checked {checked} examples, {errors} issues")
    return int(errors > 0)


if __name__ == "__main__":
    sys.exit(main())
