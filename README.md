<p align="center">
  <img src="assets/banner.svg" alt="hookenv banner" width="100%">
</p>

<h1 align="center">hookenv</h1>

<p align="center">
  <a href="https://github.com/llnzfr/hookenv/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/llnzfr/hookenv/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white">
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-green">
  <img alt="Dependencies: none" src="https://img.shields.io/badge/dependencies-none-brightgreen">
  <a href="https://github.com/llnzfr/hookenv/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/llnzfr/hookenv?style=flat&logo=github"></a>
  <a href="https://7owy.fun"><img alt="Support on 7owy.fun" src="https://img.shields.io/badge/%E2%98%95_support-7owy.fun-ff6f91"></a>
</p>

`hookenv` is a zero-dependency Python CLI that runs a command with Git's
repository-redirecting environment variables removed.

Git exports variables such as `GIT_DIR`, `GIT_WORK_TREE`, `GIT_INDEX_FILE` and
`GIT_CONFIG_COUNT`/`GIT_CONFIG_KEY_n`/`GIT_CONFIG_VALUE_n` while it runs hooks
(`pre-commit`, `pre-push`, `post-checkout`, custom `core.hooksPath` scripts). Any
`git` or test command started by the hook inherits them and can operate on the
wrong repository, or on a temporary repository the test created, instead of the
one the test set up.

```console
$ hookenv -- python -c "import os; print(os.environ.get('GIT_DIR'))"
None
$ hookenv -- pytest tests/
```

## Install

```bash
pip install git+https://github.com/llnzfr/hookenv
# or
pipx install git+https://github.com/llnzfr/hookenv
```

Python 3.11 or newer, standard library only. Works on Linux, macOS and Windows.

## Usage

```text
usage: hookenv [--list] [--keep NAME]... [--] CMD [ARGS...]
```

- `--list` prints the variable names that would be removed, one per line, and
  exits 0. A provenance line goes to stderr: `hookenv: source=git` or
  `hookenv: source=fallback (...)`.
- `--keep NAME` does not remove `NAME`. Repeatable; `--keep=NAME` also works.
  Keeping `GIT_CONFIG_COUNT` also keeps its `GIT_CONFIG_KEY_n` /
  `GIT_CONFIG_VALUE_n` pairs.
- `--` ends the options; everything after it is the command, even if it starts
  with `-`. A command can also start right after the options without `--`.

Exit status: the child's own status, like `env`/`timeout`. On POSIX, fork + exec
gives `127` when the command is not found, `126` when it is not executable, and
the child dying by a signal kills `hookenv` with the same signal. On Windows the
child's exit code is passed through (no signal parity). Usage errors exit `2` with
a message on stderr.

## What is removed

The list comes from `git rev-parse --local-env-vars`, run by `hookenv` itself
with a minimal environment so hook variables cannot change its output. If git
is not found or fails, `hookenv` prints a note to stderr and uses the built-in
list of git 2.50:

`GIT_ALTERNATE_OBJECT_DIRECTORIES`, `GIT_COMMON_DIR`, `GIT_CONFIG`,
`GIT_CONFIG_COUNT`, `GIT_CONFIG_PARAMETERS`, `GIT_DIR`, `GIT_GRAFT_FILE`,
`GIT_IMPLICIT_WORK_TREE`, `GIT_INDEX_FILE`, `GIT_NO_REPLACE_OBJECTS`,
`GIT_OBJECT_DIRECTORY`, `GIT_PREFIX`, `GIT_REPLACE_REF_BASE`, `GIT_SHALLOW_FILE`,
`GIT_WORK_TREE`.

In addition, any `GIT_CONFIG_KEY_n` / `GIT_CONFIG_VALUE_n` present in the
environment is removed, because those inject configuration (`-c` equivalents)
only together with `GIT_CONFIG_COUNT`.

Empty values count as set: they are removed too.

## What is never removed

Identification, credential and transport variables, even if a future git lists
them: `GIT_AUTHOR*`, `GIT_COMMITTER*`, `GIT_CONFIG_GLOBAL`,
`GIT_CONFIG_SYSTEM`, `GIT_CONFIG_NOSYSTEM`, `GIT_SSH*`, `GIT_ASKPASS`,
`GIT_HTTP*`, `GIT_SSL*`, `GIT_CURL*`, `GIT_CREDENTIAL*`,
`GIT_TERMINAL_PROMPT`, `GIT_PROXY*`, `GIT_TRANSPORT*`. Everything else
(`PATH`, `HOME`, `GIT_EXEC_PATH`, ...) passes through unchanged.

Matching is case-insensitive on Windows.

## Hooks

A git hook that runs tests in repositories:

```sh
#!/bin/sh
exec hookenv -- pytest -q
```

pre-commit (`.pre-commit-config.yaml`) through a `local` hook:

```yaml
repos:
  - repo: local
    hooks:
      - id: pytest
        name: pytest
        entry: hookenv -- pytest -q
        language: system
        pass_filenames: false
```

## Limitations

- It removes the variables; it does not sandbox the child. `--keep` and the
  protected prefixes exist so auth, identity and global config keep working.
- If you point `hookenv` at a `git` binary that is itself missing (empty `PATH`),
  the child will also see the reduced `PATH`.
- Windows: no signal parity (Python has no equivalent of POSIX signals);
  case-insensitive matching applies.

## Development

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## License

MIT

## Support this project

If this tool saves you time, you can support its development with crypto:

| Coin | Address |
| --- | --- |
| Bitcoin (BTC) | `bc1qnj5js9852vjmumhcdaha4mnhc7xts35s72cgwj` |
| Ethereum (ETH and EVM chains) | `0x4d294f2d6Aa0561c57BaBF7Bb232F51cC478Ccbe` |
| Solana (SOL) | `2td52UovFixDkG745QpEkVZaACpBnH1EdDWKej9oihLy` |

More about me at [7owy.fun](https://7owy.fun) · GitHub [@llnzfr](https://github.com/llnzfr).
