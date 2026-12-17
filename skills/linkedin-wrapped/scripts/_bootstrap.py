"""Make `linkedin_wrapped` importable whether or not it is pip-installed.

The skill folder can be copied to ~/.claude/skills/, far from the repo, so we
look in a few sensible places before giving up.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def _is_the_real_project(candidate: Path) -> bool:
    """Check a candidate really is this project before importing from it.

    The skill is meant to be copied to ~/.claude/skills/ and run in whatever
    folder you are standing in. Without this check, a ``src/linkedin_wrapped/``
    inside any folder you happened to cd into - an unpacked archive, a repo you
    were sent - would be imported and executed as the package.
    """
    if not (candidate / "src" / "linkedin_wrapped" / "__init__.py").is_file():
        return False
    if not (candidate / "templates" / "cards" / "01_cover.html.j2").is_file():
        return False
    pyproject = candidate / "pyproject.toml"
    if not pyproject.is_file():
        return False
    try:
        return 'name = "linkedin-wrapped"' in pyproject.read_text(encoding="utf-8")
    except OSError:
        return False


def ensure_importable() -> None:
    try:
        import linkedin_wrapped  # noqa: F401
        return
    except ModuleNotFoundError:
        pass

    candidates: list[Path] = []
    home = os.environ.get("LINKEDIN_WRAPPED_HOME")
    if home:
        candidates.append(Path(home))
    here = Path(__file__).resolve()
    # The packaged skill (scripts/package_skill.py) carries the project in
    # <skill>/project/, next to these scripts.
    candidates.append(here.parent.parent / "project")
    candidates += [*here.parents, *Path.cwd().resolve().parents, Path.cwd().resolve()]

    for candidate in candidates:
        if _is_the_real_project(candidate):
            print(f"Using the linkedin-wrapped package at {candidate}", file=sys.stderr)
            sys.path.insert(0, str(candidate / "src"))
            return

    sys.exit(
        "Could not find the linkedin_wrapped package.\n"
        "Clone https://github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude and run\n"
        "`pip install -e .`, or set LINKEDIN_WRAPPED_HOME to the repo folder."
    )
