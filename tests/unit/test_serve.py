import argparse
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from keel.cli import main, serve


@pytest.fixture(autouse=True)
def current_schema(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("keel.cli.schema_is_stale", lambda settings: False)
    monkeypatch.setattr("keel.cli.database_file", lambda url: tmp_path / "keel.db")


def test_serve_passes_overrides_to_uvicorn(monkeypatch: pytest.MonkeyPatch) -> None:
    run = MagicMock()
    monkeypatch.setattr("keel.cli.uvicorn.run", run)
    args = argparse.Namespace(
        host="0.0.0.0",
        port=9000,
        reload=True,
        log_level="debug",
    )
    assert serve(args) == 0
    run.assert_called_once()
    kwargs = run.call_args.kwargs
    assert kwargs["host"] == "0.0.0.0"
    assert kwargs["port"] == 9000
    assert kwargs["reload"] is True
    assert kwargs["log_level"] == "debug"
    assert kwargs["factory"] is True
    assert kwargs["workers"] == 1


def test_serve_uses_settings_when_flags_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from keel.settings import get_settings

    get_settings.cache_clear()
    run = MagicMock()
    monkeypatch.setattr("keel.cli.uvicorn.run", run)
    args = argparse.Namespace(host=None, port=None, reload=False, log_level=None)
    assert serve(args) == 0
    kwargs = run.call_args.kwargs
    assert kwargs["host"] == "127.0.0.1"
    assert kwargs["port"] == 8000
    assert kwargs["reload"] is False
    assert kwargs["log_level"] == "info"
    assert kwargs["workers"] == 1


def test_serve_refuses_a_stale_schema(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = MagicMock()
    monkeypatch.setattr("keel.cli.uvicorn.run", run)
    monkeypatch.setattr("keel.cli.schema_is_stale", lambda settings: True)
    args = argparse.Namespace(host=None, port=None, reload=False, log_level=None)
    assert serve(args) == 1
    run.assert_not_called()
    assert "keel db upgrade" in capsys.readouterr().err


def test_serve_refuses_a_second_process(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    run = MagicMock()
    monkeypatch.setattr("keel.cli.uvicorn.run", run)
    monkeypatch.setattr("keel.cli.acquire_serve_lock", lambda database: None)
    args = argparse.Namespace(host=None, port=None, reload=False, log_level=None)
    assert serve(args) == 1
    run.assert_not_called()
    assert "already serving" in capsys.readouterr().err


def test_serve_skips_the_lock_for_a_memory_database(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run = MagicMock()
    acquire = MagicMock()
    monkeypatch.setattr("keel.cli.uvicorn.run", run)
    monkeypatch.setattr("keel.cli.database_file", lambda url: None)
    monkeypatch.setattr("keel.cli.acquire_serve_lock", acquire)
    args = argparse.Namespace(host=None, port=None, reload=False, log_level=None)
    assert serve(args) == 0
    acquire.assert_not_called()
    assert run.call_args.kwargs["workers"] == 1


def test_unknown_command_exits() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["not-a-command"])
    assert excinfo.value.code != 0
