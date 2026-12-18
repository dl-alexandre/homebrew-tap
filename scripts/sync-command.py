#!/usr/bin/env python3
"""Keep independent repositories buildable until the command package is released."""
import argparse
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'cli-tools/command'
HEADER = '// Code generated from cli-tools/command by scripts/sync-command.py. DO NOT EDIT.\n\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    options = parser.parse_args()
    stale = []
    paths = subprocess.check_output(
        ['git', 'config', '-f', str(ROOT / '.gitmodules'), '--get-regexp', r'^submodule\..*\.path$'],
        text=True,
    )
    sources = [p for p in SOURCE.glob('*.go') if not p.name.endswith('_test.go')]
    if not sources:
        raise SystemExit('Initialize the cli-tools submodule first.')
    for line in paths.splitlines():
        folder = line.split(maxsplit=1)[1]
        if not folder.startswith('Tools/'):
            continue
        tool = ROOT / folder
        if not (tool / 'go.mod').exists():
            raise SystemExit(f'Initialize {folder} first.')
        target = tool / 'internal/fleetcmd'
        for source in sources:
            dest = target / source.name
            expected = HEADER + source.read_text()
            if dest.exists() and dest.read_text() == expected:
                continue
            if options.check:
                stale.append(str(dest.relative_to(ROOT)))
            else:
                target.mkdir(parents=True, exist_ok=True)
                dest.write_text(expected)
    if stale:
        raise SystemExit('Run python3 scripts/sync-command.py to update ' + ', '.join(stale))


if __name__ == '__main__':
    main()
