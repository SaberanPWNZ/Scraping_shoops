import ast
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parent.parent / "app"

ALLOWED = {
    "core": set(),
    "domain": {"core"},
    "schemas": {"core", "domain"},
    "infrastructure": {"core", "domain"},
    "services": {"core", "domain", "schemas", "infrastructure"},
    "tasks": {"core", "domain", "schemas", "infrastructure", "services"},
    "api": {"core", "domain", "schemas", "infrastructure", "services", "tasks"},
}
# Routers and middleware get services from api/deps.py; only the composition points open a UoW.
API_INFRASTRUCTURE = {"app.infrastructure.unit_of_work"}


def _app_imports(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module]
        elif isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        else:
            continue
        yield from (name for name in names if name.startswith("app."))


def _violations(layer: str) -> list[str]:
    found = []
    for path in sorted((APP / layer).rglob("*.py")):
        for module in _app_imports(path):
            target = module.split(".")[1]
            if target == layer:
                continue
            api_reaches_into_infrastructure = (
                layer == "api" and target == "infrastructure" and module not in API_INFRASTRUCTURE
            )
            if target not in ALLOWED[layer] or api_reaches_into_infrastructure:
                found.append(f"{path.relative_to(APP)} imports {module}")
    return found


@pytest.mark.parametrize("layer", sorted(ALLOWED))
def testLayerImportsOnlyLayersBelowIt(layer):
    assert _violations(layer) == []


def testEveryPackageHasALayerRule():
    packages = {p.name for p in APP.iterdir() if p.is_dir() and not p.name.startswith("__")}
    assert packages <= set(ALLOWED), packages - set(ALLOWED)
