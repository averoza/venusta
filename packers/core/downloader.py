from __future__ import annotations

import subprocess
from pathlib import Path


def download_upstream_package(
    package_name: str,
    cache_dir: Path,
    log_file: Path,
) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    cmd = ["pacman", "-Sw", "--noconfirm", "--cachedir", str(cache_dir), package_name]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"$ {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}\n")
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to download {package_name}: {proc.stderr}")

    candidates = sorted(
        p for p in cache_dir.glob(f"{package_name}-*.pkg.tar.*") if not p.name.endswith(".sig")
    )
    if not candidates:
        raise FileNotFoundError(f"No downloaded package archive found for {package_name}")
    return candidates[-1]