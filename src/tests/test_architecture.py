"""Architecture boundary guards: keep lower layers pure and prevent new import cycles."""

from __future__ import annotations

import ast
from collections import defaultdict
from pathlib import Path

PACKAGE_ROOT = Path(__file__).resolve().parents[1] / "complydoc"

# Existing top-level subpackage 2-cycles grandfathered at 0.8.3.
# Remove entries as they are untangled; never add new ones.
_LEGACY_TOP_LEVEL_CYCLES: frozenset[tuple[str, str]] = frozenset(
    {
        ("audit", "extraction"),
        ("audit", "report"),
        ("extraction", "loaders"),
        ("extraction", "report"),
    }
)


def _top_level_package_imports() -> dict[str, set[str]]:
    """Map each top-level subpackage to the other subpackages it imports at module level."""
    graph: dict[str, set[str]] = defaultdict(set)
    for path in sorted(PACKAGE_ROOT.rglob("*.py")):
        rel = path.relative_to(PACKAGE_ROOT)
        pkg = rel.parts[0].removesuffix(".py")
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.startswith("complydoc.")
            ):
                target = node.module.split(".")[1]
                if target != pkg:
                    graph[pkg].add(target)
    return graph


def test_utils_is_a_leaf_package() -> None:
    """`complydoc.utils` must not import from any other complydoc subpackage."""
    graph = _top_level_package_imports()
    assert graph.get("utils", set()) == set(), (
        f"complydoc.utils must stay a leaf package, found imports: {sorted(graph['utils'])}"
    )


def test_lower_layers_do_not_import_higher_layers() -> None:
    """`config`, `ingest`, and `report/models.py` must not depend on orchestration or UI layers."""
    graph = _top_level_package_imports()
    higher = {"cli", "api", "mcp", "viewer", "observe"}

    for low in ("config", "ingest"):
        leaked = graph.get(low, set()) & higher
        assert not leaked, f"complydoc.{low} imports higher layer(s): {sorted(leaked)}"

    models_path = PACKAGE_ROOT / "report" / "models.py"
    tree = ast.parse(models_path.read_text(encoding="utf-8"), filename=str(models_path))
    model_targets = {
        node.module.split(".")[1]
        for node in tree.body
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("complydoc.")
    }
    forbidden_in_models = higher | {"audit", "loaders", "extraction"}
    leaked_models = model_targets & forbidden_in_models
    assert not leaked_models, (
        f"complydoc.report.models imports forbidden layer(s): {sorted(leaked_models)}"
    )


def test_no_new_top_level_subpackage_cycles() -> None:
    """Fail if a change introduces a new direct top-level import cycle between subpackages."""
    graph = _top_level_package_imports()
    found: set[tuple[str, str]] = set()
    for a, targets in graph.items():
        for b in targets:
            if a in graph.get(b, set()):
                pair = (min(a, b), max(a, b))
                found.add(pair)

    new_cycles = found - _LEGACY_TOP_LEVEL_CYCLES
    assert not new_cycles, f"New top-level subpackage import cycle(s): {sorted(new_cycles)}"
