from __future__ import annotations

import shutil
from pathlib import Path


def apply_service_renames(staging_dir: Path, renames: dict[str, str], log_file: Path) -> None:
    if not renames:
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[service] skipped (service_renames is empty)\n")
        return

    with log_file.open("a", encoding="utf-8") as log:
        for src_rel, dst_rel in renames.items():
            src = staging_dir / src_rel.lstrip("/")
            dst = staging_dir / dst_rel.lstrip("/")
            if not src.exists():
                raise FileNotFoundError(f"Source service not found in staging: {src}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
            log.write(f"[service] {src_rel} -> {dst_rel}\n")