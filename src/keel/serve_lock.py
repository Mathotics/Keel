"""One process may serve a given database file.

Sign-in failures, the Firebase access token, and the background poller live in
process memory. A second process would split the lockout and run that poller
twice. The operating system drops this lock when the process exits.
"""

import os
import sys
from pathlib import Path
from typing import BinaryIO


def lock_path(database: Path) -> Path:
    return database.with_name(database.name + ".serve.lock")


def acquire_serve_lock(database: Path) -> BinaryIO | None:
    """Lock the database's serve file. None means another process holds it."""
    path = lock_path(database)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = path.open("a+b")
    try:
        _ensure_byte(handle)
        _lock(handle)
    except OSError:
        handle.close()
        return None
    return handle


def release_serve_lock(handle: BinaryIO) -> None:
    try:
        _unlock(handle)
    finally:
        handle.close()


def _ensure_byte(handle: BinaryIO) -> None:
    handle.seek(0, os.SEEK_END)
    if handle.tell() == 0:
        handle.write(b"\0")
        handle.flush()
    handle.seek(0)


def _lock(handle: BinaryIO) -> None:
    if sys.platform == "win32":
        import msvcrt

        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(handle: BinaryIO) -> None:
    if sys.platform == "win32":
        import msvcrt

        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            return
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
