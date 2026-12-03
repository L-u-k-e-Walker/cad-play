"""Read the UPPER_CASE numeric constants from a build123d part script without importing it.

The part scripts import build123d, which FreeCAD's Python doesn't have, so we parse
the source with ast instead of executing it.
"""

import ast
from pathlib import Path


def read_params(script: Path) -> dict:
    tree = ast.parse(Path(script).read_text(encoding="utf-8"))
    params = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name) and target.id.isupper():
                try:
                    value = ast.literal_eval(node.value)
                except ValueError:
                    continue  # e.g. EXPORT_DIR = Path(...)
                if isinstance(value, (int, float)):
                    params[target.id] = float(value)
    return params
