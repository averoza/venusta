from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def extract_package(archive_path: Path, staging_dir: Path, log_file: Path) -> None:
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    cmd = ["bsdtar", "-xpf", str(archive_path), "-C", str(staging_dir)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"$ {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}\n")
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to extract {archive_path}: {proc.stderr}")