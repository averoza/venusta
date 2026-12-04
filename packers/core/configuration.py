from __future__ import annotations

import shutil
from pathlib import Path


def apply_config_mappings(
    source_dir: Path, staging_dir: Path, mappings: dict[str, str], log_file: Path
) -> None:
    if not mappings:
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[config] skipped (config_mappings is empty)\n")
        return

    with log_file.open("a", encoding="utf-8") as log:
        for src_rel, dst_rel in mappings.items():
            src = source_dir / src_rel.lstrip("/")
            dst = staging_dir / dst_rel.lstrip("/")
            if not src.exists():
                raise FileNotFoundError(f"Config file not found: {src}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            log.write(f"[config] {src_rel} -> {dst_rel}\n")