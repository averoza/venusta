# packers/repack.py
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from packers.core.repacker import repack_compositor


def main() -> int:
    parser = argparse.ArgumentParser(description="Repack an Arch Linux compositor binary package.")
    parser.add_argument("--compositor", required=True, help="Compositor folder name under sources/")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent
    manifest = repack_compositor(args.compositor, repo_root)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())