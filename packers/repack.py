from __future__ import annotations

import argparse
import inspect
import sys
from pathlib import Path

from packers.core.repacker import repack_compositor


def main() -> int:
    parser = argparse.ArgumentParser(description="Repack an Arch Linux compositor package.")
    parser.add_argument("--compositor", required=True, help="Compositor directory name under sources/")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force repack even if same version already exists",
    )
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    sig = inspect.signature(repack_compositor)
    if "force" in sig.parameters:
        manifest = repack_compositor(args.compositor, repo_root, force=args.force)
    else:
        manifest = repack_compositor(args.compositor, repo_root)

    print(f"Done: {manifest['output_package']} (skipped={manifest.get('skipped', False)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())