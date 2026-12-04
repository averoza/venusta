from __future__ import annotations

import json
import subprocess
from pathlib import Path


def format_release_tag(compositor: str, full_version: str) -> str:
    return f"{compositor}/{full_version}"


def format_release_title(compositor: str, full_version: str) -> str:
    tag_name = format_release_tag(compositor, full_version)
    return tag_name.replace("/", " version ", 1)


def is_version_released(compositor: str, full_version: str) -> bool:
    if not full_version:
        return False
    tag_name = format_release_tag(compositor, full_version)
    proc = subprocess.run(
        ["gh", "release", "view", tag_name],
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode == 0


def publish_github_release(compositor: str, repo_root: Path) -> str:
    manifest_path = (
        repo_root / "sources" / compositor / "builder" / "metadata" / "build-manifest.json"
    )
    if not manifest_path.exists():
        raise FileNotFoundError(f"build-manifest.json not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    full_version = str(manifest["full_version"])
    upstream_pkg_name = str(manifest["upstream_package"])
    pkg_path = repo_root / str(manifest["output_package"])

    if not pkg_path.exists():
        raise FileNotFoundError(f"Output package not found: {pkg_path}")

    sha_path = Path(f"{pkg_path}.sha256")
    if not sha_path.exists():
        alt_sha = pkg_path.parent.parent / "metadata" / f"{pkg_path.name}.sha256"
        if alt_sha.exists():
            sha_path = alt_sha

    tag_name = format_release_tag(compositor, full_version)
    title = format_release_title(compositor, full_version)
    assets = [str(pkg_path), str(manifest_path)]
    if sha_path.exists():
        assets.append(str(sha_path))

    cmd = [
        "gh",
        "release",
        "create",
        tag_name,
        *assets,
        "--title",
        title,
        "--notes",
        f"Repackaged `{upstream_pkg_name}` version `{full_version}`.",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to publish GitHub release '{tag_name}': {proc.stderr}")

    return tag_name