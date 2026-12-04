from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path


def validate_package(pkg_path: Path, metadata_out_dir: Path, log_file: Path) -> dict[str, str]:
    if not pkg_path.exists() or not pkg_path.name.endswith(".pkg.tar.zst"):
        raise FileNotFoundError(f"Invalid or missing .pkg.tar.zst artifact: {pkg_path}")

    proc = subprocess.run(["bsdtar", "-tf", str(pkg_path)], capture_output=True, text=True, check=False)
    with log_file.open("a", encoding="utf-8") as log:
        log.write(f"$ bsdtar -tf {pkg_path}\n{proc.stdout}\n{proc.stderr}\n")
    if proc.returncode != 0:
        raise RuntimeError(f"Package archive check failed: {proc.stderr}")

    listing: set[str] = set()
    for raw_line in proc.stdout.splitlines():
        entry = raw_line.strip()
        if not entry:
            continue
        while entry.startswith("./"):
            entry = entry[2:]
        entry = entry.strip("/")
        if entry:
            listing.add(entry)

    for required in (".PKGINFO", ".MTREE"):
        if required not in listing:
            sample = sorted(listing)[:20]
            raise ValueError(
                f"Missing required metadata file {required} inside {pkg_path}. Sample entries: {sample}"
            )

    sha256 = hashlib.sha256(pkg_path.read_bytes()).hexdigest()
    metadata_out_dir.mkdir(parents=True, exist_ok=True)
    checksum_file = metadata_out_dir / f"{pkg_path.name}.sha256"
    checksum_file.write_text(f"{sha256}  {pkg_path.name}\n", encoding="utf-8")

    return {"package": pkg_path.name, "sha256": sha256}