import importlib.util
from pathlib import Path
import unittest


def load_examples():
    path = Path(__file__).resolve().parents[1] / "check-cli-examples.py"
    spec = importlib.util.spec_from_file_location("cli_examples", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


examples = load_examples()
SCHEMA = {
    "name": "demo",
    "flags": [{"name": "profile", "type": "string"}],
    "commands": [
        {"path": "files", "aliases": ["f"], "flags": [{"name": "json", "type": "bool"}]},
        {"path": "files list", "flags": [{"name": "query", "type": "string"}]},
    ],
}


class ExamplesTest(unittest.TestCase):
    def test_valid_examples(self):
        doc = """```bash
$ demo --profile test f list --json --query 'a b' | jq .
demo files list > out.txt
demo files list -- --other
```
demo something unrelated
"""
        commands = list(examples.commands(doc, "demo"))
        self.assertEqual(len(commands), 3)
        for _, tokens in commands:
            self.assertIsNone(examples.validate(SCHEMA, tokens))

    def test_bad_examples(self):
        for args in ("unknown", "files bad", "files list --bogus", "files list --query"):
            self.assertTrue(examples.validate(SCHEMA, args.split()))
