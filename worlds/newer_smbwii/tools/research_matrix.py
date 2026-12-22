"""Generate a complete declared-option inventory from the pinned NSMBW reference, without importing it."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / "vendor/NSMBW-AP/worlds/nsmbw/options.py"
    tree = ast.parse(source.read_text(encoding="utf-8-sig"))
    options = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "NSMBWOptions")
    rows = [node for node in options.body if isinstance(node, ast.AnnAssign)]
    header = """# NSMBW AP declared option inventory

Generated from the exact reference commit in `manifests/upstream.lock.json`.
This inventories every annotated `NSMBWOptions` field. A declaration is **not**
proof of complete game-side implementation. Each field still requires a traced
generation/client/patch path and runtime tests before parity can be claimed.
This inventory belongs to the initial reference survey. The current native
transport prototype is documented in [prototype_status.md](prototype_status.md);
full reference gameplay features remain unported.
See [feature_matrix.md](feature_matrix.md) for the initial implementation survey.

| Field | Option type | Source line | Newer status |
| --- | --- | --- | --- |
"""
    lines = [header]
    for row in rows:
        lines.append(f"| `{ast.unparse(row.target)}` | `{ast.unparse(row.annotation)}` | {row.lineno} | Not ported |\n")
    (ROOT / "docs/reference_options.md").write_text("".join(lines), encoding="utf-8")
    print(f"Inventoried {len(rows)} declared reference options.")


if __name__ == "__main__":
    main()
