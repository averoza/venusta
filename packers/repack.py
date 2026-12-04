from __future__ import annotations

import argparse
import sys
from pathlib import Path

from packers.core.repacker import repack_compositor


def _discover_compositors(repo_root: Path) -> list[str]:
    sources_dir = repo_root / "sources"
    if not sources_dir.exists():
        return []
    return sorted(
        entry.name
        for entry in sources_dir.iterdir()
        if entry.is_dir() and (entry / "metadata.json").exists()
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Repack Arch Linux compositor packages")
    parser.add_argument(
        "compositor",
        nargs="?",
        default="",
        help="Compositor folder name under sources/ (leave empty for all)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Build all compositors found under sources/",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force rebuild even if version is already built",
    )
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent

    if args.all or not args.compositor.strip():
        targets = _discover_compositors(repo_root)
    else:
        targets = [args.compositor.strip()]

    if not targets:
        print("No compositor packages found to build.", file=sys.stderr)
        return 1

    failures: list[tuple[str, str]] = []
    for name in targets:
        print(f"=== Building compositor: {name} ===")
        try:
            result = repack_compositor(name, repo_root=repo_root, force=args.force)
            print(f"[done] {name}: {result}")
        except Exception as exc:
            print(f"[error] {name}: {exc}", file=sys.stderr)
            failures.append((name, str(exc)))

    if failures:
        print(f"Completed with {len(failures)} failure(s): {[n for n, _ in failures]}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())