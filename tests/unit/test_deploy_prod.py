"""Tag fetch must not talk to SSH origin after HTTPS already worked."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "deploy-prod.sh"


def _working_bash() -> str | None:
    """Return a bash that can run a script. The Windows launcher cannot."""
    candidates: list[Path] = []
    found = shutil.which("bash")
    if found:
        candidates.append(Path(found))
    git = shutil.which("git")
    if git:
        git_path = Path(git)
        candidates.append(git_path.parents[1] / "bin" / "bash.exe")
    seen: set[Path] = set()
    for candidate in candidates:
        if candidate in seen or not candidate.is_file():
            continue
        seen.add(candidate)
        try:
            probe = subprocess.run(
                [str(candidate), "-c", "echo ok"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        if probe.returncode == 0 and probe.stdout.strip() == "ok":
            return str(candidate)
    return None


BASH = _working_bash()
pytestmark = pytest.mark.skipif(BASH is None, reason="bash is required")


def _fetch(tmp_path: Path, *, token: str, fail_https: bool) -> list[str]:
    log = tmp_path / "fetches.txt"
    body = f"""
set -euo pipefail
source "{SCRIPT.as_posix()}"
github_basic_extraheader() {{ printf 'AUTHORIZATION: basic dGVzdA=='; }}
git_fetch() {{
  printf '%s\\n' "$*" >> "{log.as_posix()}"
  if [[ "${{FAIL_HTTPS:-}}" == 1 && "$*" == *github.com/* ]]; then
    return 1
  fi
}}
fetch_version_tags
"""
    env = os.environ.copy()
    env["GITHUB_REPOSITORY"] = "Mathotics/Keel"
    env.pop("GITHUB_TOKEN", None)
    if token:
        env["GITHUB_TOKEN"] = token
    if fail_https:
        env["FAIL_HTTPS"] = "1"
    else:
        env.pop("FAIL_HTTPS", None)
    assert BASH is not None
    completed = subprocess.run(
        [BASH, "-c", body],
        check=False,
        env=env,
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if completed.returncode != 0:
        raise AssertionError(completed.stderr or completed.stdout)
    return log.read_text(encoding="utf-8").splitlines()


def test_https_success_skips_origin(tmp_path: Path) -> None:
    lines = _fetch(tmp_path, token="token", fail_https=False)
    assert len(lines) == 1
    assert "https://github.com/Mathotics/Keel.git" in lines[0]
    assert "origin" not in lines[0].split()


def test_https_failure_falls_back_to_origin(tmp_path: Path) -> None:
    lines = _fetch(tmp_path, token="token", fail_https=True)
    assert len(lines) == 2
    assert "https://github.com/Mathotics/Keel.git" in lines[0]
    assert lines[1].split()[0] == "origin"


def test_missing_token_uses_origin(tmp_path: Path) -> None:
    lines = _fetch(tmp_path, token="", fail_https=False)
    assert lines == ["origin +refs/tags/*:refs/tags/*"]
