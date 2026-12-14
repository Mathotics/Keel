import os
import subprocess
import sys
from pathlib import Path

from keel.serve_lock import acquire_serve_lock, release_serve_lock

_PROBE = """
import sys
from pathlib import Path

from keel.serve_lock import acquire_serve_lock, release_serve_lock

handle = acquire_serve_lock(Path(sys.argv[1]))
if handle is None:
    sys.exit(2)
release_serve_lock(handle)
"""


def _probe(database: Path) -> int:
    src = Path(__file__).resolve().parents[2] / "src"
    env = os.environ.copy()
    env["PYTHONPATH"] = str(src) + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        [sys.executable, "-c", _PROBE, str(database)],
        check=False,
        env=env,
        capture_output=True,
    )
    return completed.returncode


def test_a_second_process_cannot_serve_the_same_database(tmp_path: Path) -> None:
    database = tmp_path / "keel.db"
    held = acquire_serve_lock(database)
    assert held is not None
    try:
        assert _probe(database) == 2
    finally:
        release_serve_lock(held)
    assert _probe(database) == 0
