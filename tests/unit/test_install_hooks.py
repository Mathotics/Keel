import importlib.util
import os
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

_ROOT = Path(__file__).resolve().parents[2]


def _install_hooks() -> Any:
    path = _ROOT / ".dev" / "install_hooks.py"
    spec = importlib.util.spec_from_file_location("install_hooks", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


install_hooks: Any = _install_hooks()


def _cache(directory: Path, rows: list[tuple[str, str, str]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(directory / "db.db")) as db, db:
        db.execute(
            "CREATE TABLE repos (repo TEXT NOT NULL, ref TEXT NOT NULL, "
            "path TEXT NOT NULL, PRIMARY KEY (repo, ref))"
        )
        db.executemany("INSERT INTO repos VALUES (?, ?, ?)", rows)


def _repos(directory: Path) -> list[str]:
    with closing(sqlite3.connect(directory / "db.db")) as db:
        return sorted(row[0] for row in db.execute("SELECT repo FROM repos"))


def _deny(monkeypatch: pytest.MonkeyPatch, locked: Path) -> None:
    real_listdir = os.listdir

    def listdir(path: str) -> list[str]:
        if Path(path) == locked:
            raise PermissionError(path)
        return real_listdir(path)

    monkeypatch.setattr(os, "listdir", listdir)


def test_pre_commit_cache_follows_pre_commit(tmp_path: Path) -> None:
    home = {"PRE_COMMIT_HOME": str(tmp_path / "home")}
    assert install_hooks.pre_commit_cache(home) == tmp_path / "home"
    xdg = {"XDG_CACHE_HOME": str(tmp_path / "xdg")}
    assert install_hooks.pre_commit_cache(xdg) == tmp_path / "xdg" / "pre-commit"


def test_clones_that_cannot_be_opened_are_forgotten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    good = tmp_path / "repogood"
    locked = tmp_path / "repolocked"
    good.mkdir()
    locked.mkdir()
    _cache(
        tmp_path,
        [
            ("https://example.test/good", "v1", str(good)),
            ("https://example.test/locked", "v1", str(locked)),
            ("https://example.test/gone", "v1", str(tmp_path / "repogone")),
        ],
    )
    _deny(monkeypatch, locked)

    dropped = install_hooks.drop_unreadable(tmp_path)

    assert sorted(dropped) == sorted([str(locked), str(tmp_path / "repogone")])
    assert _repos(tmp_path) == ["https://example.test/good"]


def test_a_missing_cache_is_left_alone(tmp_path: Path) -> None:
    assert install_hooks.drop_unreadable(tmp_path / "nothing") == []


def test_a_locked_virtualenv_cache_gets_another_folder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default = tmp_path / "pypa" / "virtualenv" / "Cache"
    default.mkdir(parents=True)
    monkeypatch.setattr(install_hooks, "virtualenv_cache", lambda env: default)
    _deny(monkeypatch, default)

    env, locked = install_hooks.hook_environment({})

    assert locked == default
    fallback = default.with_name(install_hooks.FALLBACK_VIRTUALENV_CACHE)
    assert env["VIRTUALENV_OVERRIDE_APP_DATA"] == str(fallback)


def test_an_open_or_chosen_virtualenv_cache_is_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    default = tmp_path / "Cache"
    default.mkdir()
    monkeypatch.setattr(install_hooks, "virtualenv_cache", lambda env: default)

    env, locked = install_hooks.hook_environment({})
    assert locked is None
    assert "VIRTUALENV_OVERRIDE_APP_DATA" not in env

    _deny(monkeypatch, default)
    chosen = {"VIRTUALENV_OVERRIDE_APP_DATA": str(tmp_path / "mine")}
    env, locked = install_hooks.hook_environment(chosen)
    assert locked is None
    assert env == chosen


def test_main_reports_the_leftovers_and_installs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _cache(tmp_path, [("https://example.test/gone", "v1", str(tmp_path / "gone"))])
    monkeypatch.setenv("PRE_COMMIT_HOME", str(tmp_path))
    monkeypatch.setattr(install_hooks, "is_elevated", lambda: False)
    monkeypatch.setattr(install_hooks, "virtualenv_cache", lambda env: None)
    calls: list[list[str]] = []

    def call(command: list[str], env: dict[str, str]) -> int:
        calls.append(command)
        return 0

    monkeypatch.setattr(subprocess, "call", call)

    assert install_hooks.main() == 0

    out = capsys.readouterr().out
    assert "cloned again" in out
    assert str(tmp_path / "gone") in out
    assert _repos(tmp_path) == []
    assert calls[0][-3:] == ["pre_commit", "install", "--install-hooks"]
