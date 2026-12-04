# packers/discover.py
from __future__ import annotations

import json
import sys
from pathlib import Path


def discover_compositors(source_root: Path) -> list[str]:
    if not source_root.exists():
        return []
    found: list[str] = []
    for child in sorted(source_root.iterdir()):
        if child.is_dir() and (child / "metadata.json").is_file():
            found.append(child.name)
    return found


def main() -> int:
    repo_root = Path(__file__).resolve().parent.parent
    compositors = discover_compositors(repo_root / "sources")
    print(json.dumps({"compositor": compositors}))
    return 0


if __name__ == "__main__":
    sys.exit(main())