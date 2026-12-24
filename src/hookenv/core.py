"""Environment cleanup and command execution for hookenv."""

from __future__ import annotations

import errno
import os
import re
import shutil
import signal
import subprocess
import sys
from dataclasses import dataclass

# Same names git 2.50 prints for `git rev-parse --local-env-vars`.
FALLBACK_VARS = (
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_COMMON_DIR",
    "GIT_CONFIG",
    "GIT_CONFIG_COUNT",
    "GIT_CONFIG_PARAMETERS",
    "GIT_DIR",
    "GIT_GRAFT_FILE",
    "GIT_IMPLICIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_NO_REPLACE_OBJECTS",
    "GIT_OBJECT_DIRECTORY",
    "GIT_PREFIX",
    "GIT_REPLACE_REF_BASE",
    "GIT_SHALLOW_FILE",
    "GIT_WORK_TREE",
)

# Never removed, even if a git version lists them: identification, auth, transport.
PROTECTED_PREFIXES = (
    "GIT_AUTHOR",
    "GIT_ASKPASS",
    "GIT_COMMITTER",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_CONFIG_SYSTEM",
    "GIT_CREDENTIAL",
    "GIT_CURL",
    "GIT_HTTP",
    "GIT_PROXY",
    "GIT_SSH",
    "GIT_SSL",
    "GIT_TERMINAL_PROMPT",
    "GIT_TRANSPORT",
)

_CONFIG_PAIR_RE = re.compile(r"^GIT_CONFIG_(?:KEY|VALUE)_[0-9]+$", re.IGNORECASE)


@dataclass
class RemovalPlan:
    names: list[str]
    source: str  # "git" or "fallback"
    note: str = ""


def is_protected(name: str) -> bool:
    upper = name.upper()
    return any(upper.startswith(prefix) for prefix in PROTECTED_PREFIXES)


def _norm(name: str, case_insensitive: bool) -> str:
    return name.upper() if case_insensitive else name


def _is_case_insensitive(value: bool | None) -> bool:
    return os.name == "nt" if value is None else value


def _git_local_env_vars() -> tuple[list[str] | None, str]:
    """Ask git for the list, with a minimal environment so hooks' variables cannot confuse it."""
    git = shutil.which("git")
    if not git:
        return None, "git not found; using the built-in variable list"
    minimal = {k: v for k, v in os.environ.items() if k.upper() in ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC")}
    try:
        proc = subprocess.run(
            [git, "rev-parse", "--local-env-vars"],
            capture_output=True,
            text=True,
            env=minimal,
            timeout=5,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, f"git failed ({exc.__class__.__name__}); using the built-in variable list"
    if proc.returncode != 0:
        return None, f"git rev-parse failed (exit {proc.returncode}); using the built-in variable list"
    names = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    if not names:
        return None, "git returned no variable names; using the built-in variable list"
    return names, ""


def removal_plan(
    env: dict[str, str] | None = None,
    keep: tuple[str, ...] | list[str] = (),
    case_insensitive: bool | None = None,
    local_vars: list[str] | None = None,
) -> RemovalPlan:
    """Decide which environment variables to remove."""
    env = os.environ if env is None else env
    ci = _is_case_insensitive(case_insensitive)
    if local_vars is None:
        tokens, note = _git_local_env_vars()
        if tokens is None:
            tokens = list(FALLBACK_VARS)
            source = "fallback"
        else:
            source = "git"
    else:
        tokens, note, source = local_vars, "", "fallback"
    keep_norm = {_norm(name, ci) for name in keep}
    keep_count = _norm("GIT_CONFIG_COUNT", ci) in keep_norm
    candidates: dict[str, str] = {}

    def add(name: str) -> None:
        norm = _norm(name, ci)
        if not norm or norm in keep_norm or is_protected(name):
            return
        candidates.setdefault(norm, name)

    for name in tokens:
        add(name)
    for name in env:
        if _CONFIG_PAIR_RE.match(name) and not keep_count:
            add(name)
    names = sorted(candidates.values(), key=str.upper)
    return RemovalPlan(names=names, source=source, note=note)


def build_env(
    env: dict[str, str],
    plan: RemovalPlan,
    keep: tuple[str, ...] | list[str] = (),
    case_insensitive: bool | None = None,
) -> dict[str, str]:
    """Return a copy of env without the planned names."""
    ci = _is_case_insensitive(case_insensitive)
    keep_norm = {_norm(name, ci) for name in keep}
    remove = {_norm(name, ci) for name in plan.names} - keep_norm
    return {key: value for key, value in env.items() if _norm(key, ci) not in remove}


def run(argv: list[str], env: dict[str, str] | None = None) -> int:
    """Run argv with env and return the child's exit status.

    POSIX: fork + exec in a child, so 127 (not found), 126 (not executable) and
    death by signal behave like a shell. Windows: subprocess.call; no signal parity.
    """
    env = os.environ if env is None else env
    if os.name == "nt":
        try:
            return subprocess.call(argv, env=env)
        except FileNotFoundError:
            return 127
        except OSError:
            return 126
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid == 0:  # pragma: no cover - exercised through the parent in tests
        try:
            os.execvpe(argv[0], argv, env)
        except OSError as exc:
            os._exit(127 if exc.errno == errno.ENOENT else 126)
        except BaseException:
            os._exit(126)
        os._exit(126)
    while True:
        try:
            _, status = os.waitpid(pid, 0)
            break
        except InterruptedError:
            continue
    if os.WIFEXITED(status):
        return os.WEXITSTATUS(status)
    if os.WIFSIGNALED(status):
        sig = os.WTERMSIG(status)
        signal.signal(sig, signal.SIG_DFL)
        os.kill(os.getpid(), sig)
        return 128 + sig
    return 1
