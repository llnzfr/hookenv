"""Command line interface for hookenv."""

from __future__ import annotations

import os
import sys

from . import __version__, core

USAGE = "usage: hookenv [--list] [--keep NAME]... [--] CMD [ARGS...]"

HELP = f"""{USAGE}

Run CMD with Git's repository-redirecting environment variables removed.

  --list       print the variable names that would be removed, then exit
  --keep NAME  do not remove NAME (repeatable); keeping GIT_CONFIG_COUNT also
               keeps its GIT_CONFIG_KEY_n / GIT_CONFIG_VALUE_n pairs
  --            end of options; CMD starts here
  --version, -h

Exit status: the child's own status (127 not found, 126 not executable);
2 for usage errors."""


class UsageError(Exception):
    pass


def parse_args(argv: list[str]):
    keeps: list[str] = []
    list_mode = show_help = show_version = False
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--":
            i += 1
            break
        if arg == "--list":
            list_mode = True
            i += 1
        elif arg == "--keep":
            if i + 1 >= len(argv) or not argv[i + 1] or argv[i + 1].startswith("-"):
                raise UsageError("--keep needs a NAME")
            keeps.append(argv[i + 1])
            i += 2
        elif arg.startswith("--keep="):
            value = arg.split("=", 1)[1]
            if not value:
                raise UsageError("--keep needs a NAME")
            keeps.append(value)
            i += 1
        elif arg in ("-h", "--help"):
            show_help = True
            i += 1
        elif arg == "--version":
            show_version = True
            i += 1
        elif arg.startswith("-") and arg != "-":
            raise UsageError(f"unknown option {arg}")
        else:
            break
    return keeps, list_mode, show_help, show_version, argv[i:]


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    try:
        keeps, list_mode, show_help, show_version, command = parse_args(argv)
    except UsageError as exc:
        print(f"hookenv: {exc}\n{USAGE}", file=sys.stderr)
        return 2
    if show_help:
        print(HELP)
        return 0
    if show_version:
        print(f"hookenv {__version__}")
        return 0
    plan = core.removal_plan(os.environ, keep=keeps)
    if list_mode:
        for name in plan.names:
            print(name)
        detail = f"source={plan.source}" + (f" ({plan.note})" if plan.note else "")
        print(f"hookenv: {detail}", file=sys.stderr)
        return 0
    if not command:
        print(f"hookenv: no command given\n{USAGE}", file=sys.stderr)
        return 2
    if plan.note:
        print(f"hookenv: {plan.note}", file=sys.stderr)
        sys.stderr.flush()
    child_env = core.build_env(os.environ, plan, keep=keeps)
    return core.run(command, child_env)
