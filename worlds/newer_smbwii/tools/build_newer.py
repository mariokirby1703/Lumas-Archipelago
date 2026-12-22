"""Validate pinned upstream and build the unmodified Newer project before adding AP hooks."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def preflight(source):
    expected = json.loads((ROOT / "manifests/upstream.lock.json").read_text(encoding="utf-8"))["newer"]["commit"]
    actual = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    issues = []
    if actual != expected:
        issues.append(f"Newer commit mismatch: expected {expected}, found {actual}")
    dirty = subprocess.check_output(["git", "-C", str(source), "status", "--porcelain", "--untracked-files=no"], text=True)
    if dirty.strip():
        issues.append("Tracked upstream source is modified; baseline build requires unmodified sources.")
    for module, package in (("yaml", "PyYAML"), ("elftools", "pyelftools")):
        if importlib.util.find_spec(module) is None:
            issues.append(f"Missing Python dependency: {package} (install requirements-build.txt)")
    if sys.platform == "win32":
        gcc = Path("C:/devkitPro/devkitPPC/bin/powerpc-eabi-gcc.exe")
    else:
        gcc = Path("/opt/devkitpro/devkitPPC/bin/powerpc-eabi-gcc")
    linker = gcc.with_name("powerpc-eabi-ld.exe" if sys.platform == "win32" else "powerpc-eabi-ld")
    for tool in (linker,):
        if not tool.is_file():
            issues.append(f"Missing devkitPPC tool at upstream default: {tool}")
    cw = source / "Kamek/tools/cw"
    for filename in ("mwcceppc.exe", "mwasmeppc.exe"):
        if not (cw / filename).is_file():
            issues.append(f"Missing licensed CodeWarrior tool: Kamek/tools/cw/{filename}")
    if not (cw / "license.dat").is_file() and not os.environ.get("LM_LICENSE_FILE"):
        issues.append("Missing CodeWarrior license.dat or LM_LICENSE_FILE configuration")
    return {"upstream_commit": actual, "baseline_only": True, "ready": not issues, "issues": issues}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "vendor/NewerSMBW")
    parser.add_argument("--check", action="store_true", help="Only check prerequisites")
    args = parser.parse_args()
    report = preflight(args.source)
    (ROOT / "local").mkdir(exist_ok=True)
    (ROOT / "local/build-preflight.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for issue in report["issues"]:
        print(issue)
    if not report["ready"]:
        print("BLOCKED: baseline build cannot run. See docs/build.md.")
        return 1
    if args.check:
        print("Prerequisites found. This preflight does not compile or verify v1.30 compatibility.")
        return 0
    return subprocess.run([sys.executable, "makeGame.py", "NewerProject.yaml"], cwd=args.source / "Kamek").returncode


if __name__ == "__main__":
    raise SystemExit(main())
