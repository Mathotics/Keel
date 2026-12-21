import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ("deploy-worktree.ps1", "deploy-worktree.sh", "deploy-worktree.bat")


def _bash_executable() -> str | None:
    git = shutil.which("git")
    if git is not None:
        candidate = Path(git).resolve().parent.parent / "bin" / "bash.exe"
        if candidate.is_file():
            return str(candidate)
    found = shutil.which("bash")
    if found is None:
        return None
    if Path(found).match("System32/bash.exe"):
        return None
    return found


def _runners() -> list[str]:
    found: list[str] = []
    if os.name == "nt" and shutil.which("powershell"):
        found.append("powershell")
    if os.name == "nt" and shutil.which("cmd"):
        found.append("bat")
    if _bash_executable() is not None:
        found.append("bash")
    return found


RUNNERS = _runners()


def _git_env() -> dict[str, str]:
    merged = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "PRE_COMMIT"))
    }
    merged["GIT_AUTHOR_NAME"] = "Test"
    merged["GIT_AUTHOR_EMAIL"] = "test@example.com"
    merged["GIT_COMMITTER_NAME"] = "Test"
    merged["GIT_COMMITTER_EMAIL"] = "test@example.com"
    merged["PRE_COMMIT_ALLOW_NO_CONFIG"] = "1"
    return merged


def _git(repo: Path, *args: str) -> None:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=False,
        capture_output=True,
        text=True,
        env=_git_env(),
    )
    if completed.returncode != 0:
        raise AssertionError(completed.stdout + completed.stderr)


def _run(
    runner: str,
    repo: Path,
    *args: str,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    start = cwd or repo
    script = (
        start
        / "scripts"
        / {
            "powershell": "deploy-worktree.ps1",
            "bat": "deploy-worktree.bat",
            "bash": "deploy-worktree.sh",
        }[runner]
    )
    if runner == "powershell":
        command = [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            *args,
        ]
    elif runner == "bat":
        command = ["cmd", "/c", str(script), *args]
    else:
        bash = _bash_executable()
        assert bash is not None
        command = [bash, str(script), *args]
    return subprocess.run(
        command,
        cwd=cwd or repo,
        check=False,
        capture_output=True,
        text=True,
        env=_git_env(),
    )


def _output(completed: subprocess.CompletedProcess[str]) -> str:
    return completed.stdout + completed.stderr


def _build(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "commit.gpgsign", "false")
    (repo / "README").write_text("base\n", encoding="utf-8")
    _git(repo, "add", "README")
    _git(repo, "commit", "-m", "base")
    parent = Path(str(repo) + ".worktrees")
    parent.mkdir()
    _git(repo, "worktree", "add", "-b", "started-wt", str(parent / "started-wt"))
    destination = repo / "scripts"
    destination.mkdir()
    for name in SCRIPTS:
        shutil.copyfile(ROOT / "scripts" / name, destination / name)
    worktree_scripts = parent / "started-wt" / "scripts"
    worktree_scripts.mkdir()
    for name in SCRIPTS:
        shutil.copyfile(ROOT / "scripts" / name, worktree_scripts / name)
    return repo


@pytest.mark.skipif(not RUNNERS, reason="no shell can run deploy-worktree")
@pytest.mark.parametrize("runner", RUNNERS)
def test_help_and_rejected_arguments(runner: str, tmp_path: Path) -> None:
    repo = _build(tmp_path)
    help_run = _run(runner, repo, "--help")
    assert help_run.returncode == 0, _output(help_run)
    assert "--skip-main-check" in help_run.stdout
    unknown = _run(runner, repo, "topic", "--nope")
    assert unknown.returncode == 1, _output(unknown)
    assert "unknown option: --nope" in _output(unknown)


@pytest.mark.skipif(not RUNNERS, reason="no shell can run deploy-worktree")
@pytest.mark.parametrize("runner", RUNNERS)
def test_known_options_are_accepted(runner: str, tmp_path: Path) -> None:
    repo = _build(tmp_path)
    done = _run(runner, repo, "topic", "--skip-main-check")
    text = _output(done)
    assert "unknown option" not in text, text
    assert done.returncode != 0, text
    assert "not a linked worktree" not in text, text


@pytest.mark.skipif(not RUNNERS, reason="no shell can run deploy-worktree")
@pytest.mark.parametrize("runner", RUNNERS)
def test_deploy_worktree_can_start_from_a_linked_worktree(
    runner: str, tmp_path: Path
) -> None:
    repo = _build(tmp_path)
    started = Path(str(repo) + ".worktrees") / "started-wt"
    done = _run(runner, repo, "from-linked", cwd=started)
    text = _output(done)
    assert "not a linked worktree" not in text, text
    assert "main repository checkout" not in text, text
    assert done.returncode != 0, text
