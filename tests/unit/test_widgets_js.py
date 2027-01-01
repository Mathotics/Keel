import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_widget_refresh_updates_the_heading_count() -> None:
    node = shutil.which("node")
    assert node
    completed = subprocess.run(
        [node, "--test", "tests/js/widgets-refresh.test.js"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
