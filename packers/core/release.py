from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path


def format_release_tag(compositor: str, full_version: str) -> str:
    return f"{compositor}/{full_version}"


def format_release_title(compositor: str, full_version: str) -> str:
    tag_name = format_release_tag(compositor, full_version)
    return tag_name.replace("/", " version ", 1)


def _run_gh(args: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    gh_bin = shutil.which("gh")
    if not gh_bin:
        raise RuntimeError("GitHub CLI ('gh') is not installed or not found in PATH")
    return subprocess.run(
        [gh_bin, *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def is_version_released(compositor: str, full_version: str, repo_root: Path | None = None) -> bool:
    if not full_version:
        return False
    root = repo_root or Path(__file__).resolve().parent.parent.parent
    tag_name = format_release_tag(compositor, full_version)
    proc = _run_gh(["release", "view", tag_name, "--json", "tagName"], cwd=root)
    return proc.returncode == 0


def _ensure_sha256_file(pkg_path: Path, builder_dir: Path) -> Path:
    candidates = [
        Path(f"{pkg_path}.sha256"),
        builder_dir / "metadata" / f"{pkg_path.name}.sha256",
    ]
    for path in candidates:
        if path.exists():
            return path

    digest = hashlib.sha256(pkg_path.read_bytes()).hexdigest()
    out_sha = candidates[0]
    out_sha.write_text(f"{digest}  {pkg_path.name}\n", encoding="utf-8")
    return out_sha


def publish_github_release(compositor: str, repo_root: Path, force: bool = False) -> str:
    builder_dir = repo_root / "sources" / compositor / "builder"
    manifest_path = builder_dir / "metadata" / "build-manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"build-manifest.json not found: {manifest_path}")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    full_version = str(manifest.get("full_version") or "").strip()
    if not full_version:
        raise ValueError(f"Missing 'full_version' in {manifest_path}")

    upstream_pkg_name = str(manifest.get("upstream_package") or compositor).strip()
    pkg_rel = str(manifest.get("output_package") or "").strip()
    pkg_path = repo_root / pkg_rel
    if not pkg_rel or not pkg_path.exists():
        raise FileNotFoundError(f"Output package not found: {pkg_path}")

    sha_path = _ensure_sha256_file(pkg_path, builder_dir)
    tag_name = format_release_tag(compositor, full_version)
    title = format_release_title(compositor, full_version)

    already_exists = is_version_released(compositor, full_version, repo_root=repo_root)
    if already_exists and not force:
        print(f"[release] Release '{tag_name}' already exists; skipping.")
        return tag_name

    if already_exists and force:
        proc_del = _run_gh(["release", "delete", tag_name, "--yes", "--cleanup-tag"], cwd=repo_root)
        if proc_del.returncode != 0:
            raise RuntimeError(
                f"Failed to delete existing GitHub release '{tag_name}': {proc_del.stderr.strip()}"
            )

    assets = [str(pkg_path), str(manifest_path), str(sha_path)]
    cmd = [
        "release",
        "create",
        tag_name,
        *assets,
        "--title",
        title,
        "--notes",
        f"Repackaged `{upstream_pkg_name}` version `{full_version}`.",
    ]
    proc = _run_gh(cmd, cwd=repo_root)
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to publish GitHub release '{tag_name}': {proc.stderr.strip()}")

    return tag_name