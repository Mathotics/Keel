"""Third-party imports the layer contract does not see, and the contract itself."""

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOMAIN = ROOT / "src" / "keel" / "domain"
SERVICES = ROOT / "src" / "keel" / "services"
_FASTAPI = {"fastapi", "starlette"}


def _lint_imports_command() -> Path:
    name = "lint-imports.exe" if sys.platform == "win32" else "lint-imports"
    return Path(sys.executable).with_name(name)


def _imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.append(node.module)
    return found


def test_import_linter_contracts_hold() -> None:
    command = _lint_imports_command()
    assert command.is_file(), "install the dev extra so lint-imports is available"
    completed = subprocess.run(
        [str(command)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_domain_imports_only_the_standard_library() -> None:
    offenders: list[str] = []
    for path in sorted(DOMAIN.rglob("*.py")):
        for module in _imported_modules(path):
            top = module.split(".", 1)[0]
            if top == "keel":
                if module == "keel.domain" or module.startswith("keel.domain."):
                    continue
                offenders.append(f"{path.name}: {module}")
            elif top not in sys.stdlib_module_names:
                offenders.append(f"{path.name}: {module}")
    assert offenders == []


def test_services_do_not_import_fastapi() -> None:
    offenders: list[str] = []
    for path in sorted(SERVICES.rglob("*.py")):
        for module in _imported_modules(path):
            top = module.split(".", 1)[0]
            if top in _FASTAPI:
                offenders.append(f"{path.name}: {module}")
    assert offenders == []
