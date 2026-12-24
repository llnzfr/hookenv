# Changelog

## 0.1.0 - 2026-12-24

First release.

- `hookenv [--list] [--keep NAME]... [--] CMD [ARGS...]` runs `CMD` with the
  variables from `git rev-parse --local-env-vars` removed, plus every
  `GIT_CONFIG_KEY_n` / `GIT_CONFIG_VALUE_n` present in the environment.
- Built-in fallback list (git 2.50) with a provenance note on stderr when git is
  missing or fails; `--list` prints the removal names and the source
  (`source=git` / `source=fallback`).
- `--keep NAME` (repeatable) preserves a variable; keeping `GIT_CONFIG_COUNT`
  keeps its KEY/VALUE pairs. Protected prefixes (identity, credentials, transport,
  global/system config) are never removed. Case-insensitive on Windows.
- POSIX fork + exec: exit status passthrough, 127 command not found, 126 not
  executable, child signal re-raised; Windows via `subprocess.call`.
- Zero dependencies, Python 3.11+; CI on Ubuntu, Windows and macOS with Python
  3.11 and 3.14.
