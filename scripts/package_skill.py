#!/usr/bin/env python3
"""Build a self-contained Claude Skill zip: dist/linkedin-wrapped.zip.

    python scripts/package_skill.py

The skill folder in skills/linkedin-wrapped/ only holds SKILL.md and thin
wrapper scripts; on its own it cannot render anything, because the package,
the card templates and the fonts live elsewhere in the repo. This script copies
all of that into the skill under ``project/`` so the zip works wherever the
skill is installed, including claude.ai, without cloning the repo.

Only code, templates and the bundled fonts go in. No export, no ``private/``,
no ``out/``, no tests, no example cards.
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "linkedin-wrapped"
NAME = "linkedin-wrapped"

#: What the bundled ``project/`` needs to import and render. Paths are relative
#: to the repo root; directories are copied recursively.
PROJECT_FILES = ("pyproject.toml", "LICENSE", "src", "templates", "assets")

_SKIP_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache"}
_SKIP_SUFFIXES = {".pyc", ".pyo"}


def _wanted(path: Path) -> bool:
    if any(part in _SKIP_DIRS or part.endswith(".egg-info") for part in path.parts):
        return False
    return path.suffix not in _SKIP_SUFFIXES


def _copy(source: Path, destination: Path) -> None:
    if source.is_dir():
        for item in sorted(source.rglob("*")):
            if item.is_file() and _wanted(item.relative_to(source)):
                target = destination / item.relative_to(source)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, target)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def build(out_dir: Path) -> Path:
    staging = out_dir / NAME
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    _copy(SKILL / "SKILL.md", staging / "SKILL.md")
    _copy(SKILL / "scripts", staging / "scripts")
    for relative in PROJECT_FILES:
        _copy(ROOT / relative, staging / "project" / relative)

    archive = out_dir / f"{NAME}.zip"
    archive.unlink(missing_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for item in sorted(staging.rglob("*")):
            if item.is_file():
                bundle.write(item, item.relative_to(out_dir).as_posix())
    return archive


def main() -> int:
    out_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "dist"
    out_dir.mkdir(parents=True, exist_ok=True)
    archive = build(out_dir)
    size_kb = archive.stat().st_size / 1024
    print(f"Wrote {archive} ({size_kb:.0f} KB). Upload it under Skills on claude.ai.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
