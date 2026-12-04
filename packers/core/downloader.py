from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path


def _extract_pkg_fullver(filename: str, package_name: str) -> str:
    # Contoh: hyprland-0.45.0-2-x86_64.pkg.tar.zst -> 0.45.0-2
    match = re.match(
        rf"^{re.escape(package_name)}-([0-9][^/]*?)-[^-]+\.pkg\.tar\.(?:zst|xz|gz|bz2|lz4|lzo)$",
        filename,
    )
    return match.group(1) if match else filename


def _compare_versions(ver_a: str, ver_b: str) -> int:
    vercmp_bin = shutil.which("vercmp")
    if vercmp_bin:
        proc = subprocess.run([vercmp_bin, ver_a, ver_b], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            try:
                return int(proc.stdout.strip())
            except ValueError:
                pass
    if ver_a == ver_b:
        return 0
    return -1 if ver_a < ver_b else 1


def _pick_latest_archive(candidates: list[Path], package_name: str) -> Path:
    best = candidates[0]
    best_ver = _extract_pkg_fullver(best.name, package_name)
    for item in candidates[1:]:
        item_ver = _extract_pkg_fullver(item.name, package_name)
        cmp = _compare_versions(item_ver, best_ver)
        if cmp > 0 or (cmp == 0 and item.name > best.name):
            best = item
            best_ver = item_ver
    return best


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

    pattern = re.compile(
        rf"^{re.escape(package_name)}-[0-9].*\.pkg\.tar\.(?:zst|xz|gz|bz2|lz4|lzo)$"
    )
    candidates = [
        p
        for p in cache_dir.iterdir()
        if p.is_file() and not p.name.endswith(".sig") and pattern.match(p.name)
    ]
    if not candidates:
        raise FileNotFoundError(f"No downloaded package archive found for {package_name}")

    selected = _pick_latest_archive(candidates, package_name)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"[downloader] selected archive: {selected.name}\n")
    return selected