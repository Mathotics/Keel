"""Install the git hooks and hook environments, past caches this account cannot open.

pre-commit clones hook repositories into one cache that every checkout shares:
``~/.cache/pre-commit`` unless PRE_COMMIT_HOME or XDG_CACHE_HOME names another
folder. It builds Python hook environments with virtualenv, which keeps its own
cache in ``%LOCALAPPDATA%\\pypa\\virtualenv\\Cache`` on Windows.

On Windows, Python 3.13 gives a private folder an access list that only its
owner, SYSTEM, and Administrators can use. A folder made from an elevated shell
is owned by Administrators and labeled high integrity, so a normal shell can
neither open nor rename it. pre-commit then stops with
``InvalidManifestError: ...\\.pre-commit-hooks.yaml is not a file`` because its
database still lists the clone, and virtualenv stops with ``Access is denied``.

This drops the database rows for clones that cannot be opened, so pre-commit
clones them again. When virtualenv's cache cannot be opened, the install uses
another folder. Only an elevated shell can delete the old folders.
"""

from __future__ import annotations

import ctypes
import os
import sqlite3
import subprocess
import sys
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path

FALLBACK_VIRTUALENV_CACHE = "Cache-normal-shell"


def pre_commit_cache(env: Mapping[str, str]) -> Path:
    """Return the folder pre-commit uses, by pre-commit's own rules."""
    configured = env.get("PRE_COMMIT_HOME")
    if configured:
        return Path(configured)
    cache = env.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    return Path(cache) / "pre-commit"


def virtualenv_cache(env: Mapping[str, str]) -> Path | None:
    """Return virtualenv's default cache on Windows, where elevation locks it."""
    local = env.get("LOCALAPPDATA")
    if os.name != "nt" or not local:
        return None
    return Path(local) / "pypa" / "virtualenv" / "Cache"


def can_open(path: str | Path) -> bool:
    try:
        os.listdir(path)
    except OSError:
        return False
    return True


def drop_unreadable(directory: Path) -> list[str]:
    """Delete cache rows whose folder cannot be opened. Return those folders."""
    database = directory / "db.db"
    if not database.is_file():
        return []
    with closing(sqlite3.connect(database)) as db, db:
        rows = db.execute("SELECT repo, ref, path FROM repos").fetchall()
        broken = [(repo, ref, path) for repo, ref, path in rows if not can_open(path)]
        db.executemany(
            "DELETE FROM repos WHERE repo = ? AND ref = ?",
            [(repo, ref) for repo, ref, _ in broken],
        )
    return [path for _, _, path in broken]


def hook_environment(env: Mapping[str, str]) -> tuple[dict[str, str], Path | None]:
    """Return the environment for pre-commit and virtualenv's locked cache, if any."""
    prepared = dict(env)
    if prepared.get("VIRTUALENV_OVERRIDE_APP_DATA", "").strip():
        return prepared, None
    default = virtualenv_cache(env)
    if default is None or not default.exists() or can_open(default):
        return prepared, None
    fallback = default.with_name(FALLBACK_VIRTUALENV_CACHE)
    prepared["VIRTUALENV_OVERRIDE_APP_DATA"] = str(fallback)
    return prepared, default


def is_elevated() -> bool:
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def main() -> int:
    if is_elevated():
        print(
            "warning: this shell runs as administrator. Hook caches made now "
            "cannot be opened later from a normal shell. Run onboard from a "
            "normal shell.",
            file=sys.stderr,
        )
    leftovers = drop_unreadable(pre_commit_cache(os.environ))
    if leftovers:
        print("pre-commit listed hook clones this account cannot open.")
        print("They will be cloned again.")
    env, locked = hook_environment(os.environ)
    if locked is not None:
        leftovers.append(str(locked))
        print(f"virtualenv cannot open {locked}.")
        print(f"Using {env['VIRTUALENV_OVERRIDE_APP_DATA']} for this install.")
    if leftovers:
        print("An elevated shell made these folders. To delete them, run this")
        print("from PowerShell opened with Run as administrator:")
        for path in leftovers:
            print(f'  Remove-Item -Recurse -Force "{path}"')
    command = [sys.executable, "-m", "pre_commit", "install", "--install-hooks"]
    return subprocess.call(command, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
