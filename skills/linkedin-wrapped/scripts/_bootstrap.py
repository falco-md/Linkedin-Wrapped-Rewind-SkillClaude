"""Make `linkedin_wrapped` importable whether or not it is pip-installed.

The skill folder can be copied to ~/.claude/skills/, far from the repo, so we
look in a few sensible places before giving up.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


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
    candidates += [*here.parents, *Path.cwd().resolve().parents, Path.cwd().resolve()]

    for candidate in candidates:
        source = candidate / "src" / "linkedin_wrapped" / "__init__.py"
        if source.is_file():
            sys.path.insert(0, str(candidate / "src"))
            return

    sys.exit(
        "Could not find the linkedin_wrapped package.\n"
        "Clone github.com/falco-md/Linkedin-Wrapped-Rewind-SkillClaude and run `pip install -e .`,\n"
        "or set LINKEDIN_WRAPPED_HOME to the repo folder."
    )
