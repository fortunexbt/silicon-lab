"""silicon-lab ships with the standard library and nothing else."""

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_no_dependencies() -> None:
    assert "\ndependencies = []\n" in (ROOT / "pyproject.toml").read_text()
    files = sorted((ROOT / "src").rglob("*.py"))
    assert files
    for file in files:
        for node in ast.walk(ast.parse(file.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom) and not node.level:
                names = [node.module or ""]
            for name in names:
                known = {*sys.stdlib_module_names, "silicon_lab"}
                assert name.split(".")[0] in known, f"{file.name} imports {name}"
