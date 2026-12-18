# Automating the CLI tools

The tools use a shared command model. Run these examples with a binary built from
this checkout. Previously published releases may have different flags.

## Discover a tool

```sh
ups --version
ups schema | jq '.commands[] | select(.path == "ship")'
ups doctor --offline
ups auth status --offline
ups completion bash
```

`schema` returns JSON with `schema_version`, the binary name and version, global
flags, and a flat list of command paths. Each command includes help, flags,
positional arguments, and an example. Parent flags also apply to children.
Hidden commands and runtime flag values are excluded. An example that ends in
`--help` is a discovery command, not a request to the service.

`doctor --offline` and `auth status --offline` inspect local runtime and credential
sources. They never authenticate. A missing environment credential can be normal
when the tool uses a config file or keychain. Use the tool's native authentication
check to verify a session. `check-update` can contact GitHub.

## Control output and input

Place shared options **before** the command. A flag after the command can have a
different meaning, such as a file destination for Maps or a request body for ACA.

```sh
gdrv --output json files list
usm --output json config diff before.json after.json
abc --output table doctor --offline
cimis --output csv version
gpd --output markdown auth status --offline
```

- `--output json` selects the native JSON option where the command declares one.
  Result shapes remain service-specific. The offline records above also support
  CSV, Markdown, and table output.
- `--quiet` suppresses standard output or uses the tool's existing quiet mode.
- `--no-input` disconnects standard input. It never supplies confirmation or
  disables service-specific checks. Commands that require input may fail.
- Shared usage errors exit with code 2 and write a JSON `error` object to
  standard error with `code`, `message`, `hint`, and `retryable`. Commands can
  retain native error formats and exit codes. Drive's native `--json` parse
  errors use its existing `errors` array on standard error.
- Check the exit status before consuming output. Never replay a write solely
  because its response timed out.

## Preview writes

```sh
ups --dry-run ship --from 90210 --to 10001 --weight 5 --create
abc locations sync locations.csv --dry-run
x schedule run
```

For tools without an existing root dry run, the prefix `--dry-run` prints a
syntax-only preview, omits argument values and exits before running the command.
It does not validate a payload or calculate service-side effects. Drive and
Advanced Commerce retain their native root dry runs. Use a command's own
`--dry-run` after its name for a service-specific preview where supported.
Some action previews can read remote state. Only use `--yes` where the schema
declares it or aliases it to a confirmation. UPS production shipments still
require both charge and environment confirmation. X scheduled posts need an
explicit `--execute` to publish.

## Select credentials

Drive, Google Play and X keep their native profiles. For ABC, AMS, StoreKit,
CIMIS, UPS, Local UniFi and Site Manager, the prefix `--profile work` selects a
complete named set of environment credentials. For example, inject
`UPS_WORK_CLIENT_ID` and `UPS_WORK_CLIENT_SECRET` into the process, then run
`ups --profile work doctor --offline`. The selection is process-local and
does not persist credentials. Set service environment and destination options
separately. ACA uses `--config` to select its JSON configuration.

## Maintain the fleet

Each tool is a standalone Go module and builds without a local workspace file.
The [cli-tools v0.1.1 release](https://github.com/dl-alexandre/cli-tools/releases/tag/v0.1.1)
includes the `command` package. The tools in this snapshot still depend on
v0.1.0 and carry generated copies in `internal/fleetcmd`. The tap pins the
shared library revision used to generate those copies. Update that pin and
regenerate the copies together when changing the shared command code.

```sh
python3 scripts/sync-command.py
python3 scripts/sync-command.py --check
(cd cli-tools && go test -race ./...)
bin_dir=$(mktemp -d)
python3 scripts/check-cli-behavior.py --bin-dir "$bin_dir"
python3 scripts/check-cli-examples.py --bin-dir "$bin_dir"
python3 Skills/scripts/sync_cli_references.py --bin-dir "$bin_dir"
python3 Skills/scripts/sync_cli_references.py --bin-dir "$bin_dir" --check
```

The behavior check builds the release entry points and uses temporary homes
without account credentials. The README checker inspects command paths and long
flags in simple shell examples. It skips complex shell fragments and does not
verify payloads, file contents, or API responses. The skills check reads each
binary's schema and compares generated documentation. Neither checker executes
documented examples.
