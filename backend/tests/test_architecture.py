"""Rules of the codebase that a test can hold: module boundaries and money.

Phase: 8
"""

import ast
from collections.abc import Iterator
from pathlib import Path

import pytest

APP = Path(__file__).resolve().parents[1] / "app"
PRIVATE = ("models", "repository")
# The one file that must name every table: Alembic reads it.
MAY_IMPORT_ANY_MODEL = {"db_models.py"}


def sources() -> Iterator[tuple[Path, ast.Module]]:
    for path in sorted(APP.rglob("*.py")):
        yield path, ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


def module_of(path: Path) -> str | None:
    parts = path.relative_to(APP).parts
    return parts[1] if parts[0] == "modules" and len(parts) > 2 else None


def imported_names(tree: ast.Module, path: Path) -> Iterator[tuple[int, str]]:
    """Every dotted name a file imports, relative imports made absolute."""
    package = ["app", *path.relative_to(APP).parts[:-1]]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            base = package[: len(package) - node.level + 1] if node.level else []
            source = ".".join([*base, *([node.module] if node.module else [])])
            yield node.lineno, source
            for alias in node.names:
                yield node.lineno, f"{source}.{alias.name}"


def test_no_module_imports_another_modules_tables_or_queries() -> None:
    broken: set[str] = set()
    for path, tree in sources():
        if path.name in MAY_IMPORT_ANY_MODEL:
            continue
        mine = module_of(path)
        for line, name in imported_names(tree, path):
            parts = name.split(".")
            if parts[:2] != ["app", "modules"] or len(parts) < 4:
                continue
            owner, kind = parts[2], parts[3]
            if kind in PRIVATE and owner != mine:
                broken.add(f"{path.relative_to(APP).as_posix()}:{line} imports {owner}.{kind}")
    assert not broken, "import the module's service instead:\n" + "\n".join(sorted(broken))


def _names(node: ast.AST) -> str:
    found: list[str] = []
    for item in ast.walk(node):
        if isinstance(item, ast.Name):
            found.append(item.id)
        elif isinstance(item, ast.Attribute):
            found.append(item.attr)
        elif isinstance(item, ast.Constant) and isinstance(item.value, str):
            found.append(item.value)
    return " ".join(found).lower()


MONEY_WORDS = ("poisha", "price", "amount", "fee", "charge", "total", "balance", "commission")


def money_float_problems(tree: ast.Module) -> Iterator[tuple[int, str]]:
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id == "float" and any(w in _names(node) for w in MONEY_WORDS):
                yield node.lineno, "float() of money"
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
            if "poisha" in _names(node):
                # percentages shown to people are rounded straight back to a whole number
                yield node.lineno, "true division of poisha (use // or Decimal)"
        elif isinstance(node, ast.AnnAssign | ast.arg):
            target = node.arg if isinstance(node, ast.arg) else _names(node.target)
            note = node.annotation
            if note is not None and "poisha" in target and "float" in _names(note):
                yield node.lineno, "poisha typed as float"


# Whole-number percentages worked out from prices: round() gives an int, no money is stored.
PERCENT_ONLY = {
    "modules/catalog/service.py",
    "modules/content/service.py",
    "modules/search/service.py",
}


def test_money_is_never_a_float() -> None:
    problems: list[str] = []
    for path, tree in sources():
        name = path.relative_to(APP).as_posix()
        if "/tests/" in name or name == "core/money.py":
            continue
        for line, what in money_float_problems(tree):
            text = path.read_text(encoding="utf-8").splitlines()[line - 1]
            if name in PERCENT_ONLY and "* 100 /" in text:
                continue
            problems.append(f"{name}:{line} {what}")
    assert not problems, "\n".join(problems)


@pytest.mark.parametrize(
    "bad",
    [
        "x = float(data['price'])",
        "total = price_poisha / 100",
        "def f(amount_poisha: float) -> None: ...",
        "fee_poisha: float = 0",
    ],
)
def test_the_money_check_catches_floats(bad: str) -> None:
    assert list(money_float_problems(ast.parse(bad)))
