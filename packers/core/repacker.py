from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
from pathlib import Path

from packers.core.assets import apply_asset_mappings
from packers.core.binary import apply_binary_renames
from packers.core.configuration import apply_config_mappings
from packers.core.downloader import download_upstream_package
from packers.core.extractor import extract_package
from packers.core.metadata import CompositorMetadata
from packers.core.pkgbuild import generate_pkgbuild, write_mtree, write_pkginfo
from packers.core.services import apply_service_renames
from packers.core.validator import validate_package
from packers.core.versioning import build_version


def _run_compositor_hook(hook_path: Path, staging_dir: Path, builder_dir: Path, log_file: Path) -> None:
    if not hook_path.exists():
        return
    spec = importlib.util.spec_from_file_location("compositor_hook", hook_path)
    if spec and spec.loader:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if hasattr(module, "post_modify"):
            module.post_modify(staging_dir=staging_dir, builder_dir=builder_dir, log_file=log_file)


def _is_same_version_built(
    manifest_path: Path,
    output_pkg: Path,
    expected_full_version: str,
) -> dict[str, object] | None:
    if not output_pkg.exists() or not manifest_path.exists():
        return None
    try:
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None

    if existing.get("full_version") != expected_full_version:
        return None

    expected_sha256 = existing.get("sha256")
    if isinstance(expected_sha256, str) and expected_sha256:
        actual_sha256 = hashlib.sha256(output_pkg.read_bytes()).hexdigest()
        if actual_sha256 != expected_sha256:
            return None

    return existing


def repack_compositor(compositor_name: str, repo_root: Path, force: bool = False) -> dict[str, object]:
    source_dir = repo_root / "sources" / compositor_name
    meta_path = source_dir / "metadata.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"metadata.json not found for compositor '{compositor_name}' at {meta_path}")

    meta = CompositorMetadata.load(meta_path)

    builder_dir = source_dir / "builder"
    staging_dir = builder_dir / "package"
    output_dir = builder_dir / "output"
    meta_out_dir = builder_dir / "metadata"
    logs_dir = builder_dir / "logs"
    cache_dir = builder_dir / ".cache"

    for d in (staging_dir, output_dir, meta_out_dir, logs_dir, cache_dir):
        d.mkdir(parents=True, exist_ok=True)

    log_file = logs_dir / f"{compositor_name}-repack.log"
    log_file.write_text(
        f"=== Repacking {compositor_name} (source={meta.source}, pkgbuild.enabled={meta.pkgbuild.enabled}, pkgbuild.mode={meta.pkgbuild.mode}) ===\n",
        encoding="utf-8",
    )

    custom_pkgbuild_path: Path | None = None
    if meta.pkgbuild.enabled:
        candidate = source_dir / meta.pkgbuild.source
        if not candidate.exists():
            raise FileNotFoundError(f"Custom PKGBUILD not found at {candidate}")
        custom_pkgbuild_path = candidate

    build_with_custom_pkgbuild = bool(
        meta.pkgbuild.enabled and meta.pkgbuild.mode == "build" and custom_pkgbuild_path is not None
    )

    archive_path = download_upstream_package(
        meta.upstream_package,
        cache_dir,
        log_file,
        source_type=meta.source,
        custom_pkgbuild=custom_pkgbuild_path,
        build_with_custom_pkgbuild=build_with_custom_pkgbuild,
    )
    version = build_version(archive_path.name, meta.upstream_package)

    pkg_filename = f"{meta.custom_package_name}-{version.full_version}-{meta.arch[0]}.pkg.tar.zst"
    output_pkg = output_dir / pkg_filename
    manifest_path = meta_out_dir / "build-manifest.json"

    existing_manifest = None if force else _is_same_version_built(manifest_path, output_pkg, version.full_version)
    if existing_manifest is not None:
        with log_file.open("a", encoding="utf-8") as log:
            log.write(
                f"[skip] version {version.full_version} already built at {output_pkg.relative_to(repo_root)}\n"
            )
        return {
            **existing_manifest,
            "skipped": True,
        }

    extract_package(archive_path, staging_dir, log_file)

    if meta.binary_renames:
        apply_binary_renames(staging_dir, meta.binary_renames, log_file)
    else:
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[binary] skipped (binary_renames is empty)\n")

    if meta.service_renames:
        apply_service_renames(staging_dir, meta.service_renames, log_file)
    else:
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[service] skipped (service_renames is empty)\n")

    if meta.asset_mappings:
        apply_asset_mappings(source_dir, staging_dir, meta.asset_mappings, log_file)
    else:
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[asset] skipped (asset_mappings is empty)\n")

    if meta.config_mappings:
        apply_config_mappings(source_dir, staging_dir, meta.config_mappings, log_file)
    else:
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[config] skipped (config_mappings is empty)\n")

    _run_compositor_hook(source_dir / "scripts" / "repack.py", staging_dir, builder_dir, log_file)

    pkginfo_file = write_pkginfo(staging_dir, meta, version)
    mtree_file = write_mtree(staging_dir, log_file)
    generate_pkgbuild(builder_dir, meta, version, source_dir=source_dir)

    if not pkginfo_file.exists():
        raise FileNotFoundError(f".PKGINFO was not created in staging directory: {pkginfo_file}")
    if not mtree_file.exists():
        raise FileNotFoundError(f".MTREE was not created in staging directory: {mtree_file}")

    pack_cmd = ["bsdtar", "-cf", "-", "-C", str(staging_dir), "."]
    zstd_cmd = ["zstd", "-T0", "-19", "-o", str(output_pkg)]

    p1 = subprocess.Popen(pack_cmd, stdout=subprocess.PIPE)
    p2 = subprocess.run(zstd_cmd, stdin=p1.stdout, capture_output=True, text=True, check=False)
    if p1.stdout:
        p1.stdout.close()
    p1_rc = p1.wait()

    with log_file.open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(pack_cmd)} | {' '.join(zstd_cmd)}\n{p2.stderr}\n")
    if p1_rc != 0 or p2.returncode != 0:
        raise RuntimeError(f"Failed to build .pkg.tar.zst archive: {p2.stderr}")

    validation = validate_package(output_pkg, meta_out_dir, log_file)

    manifest: dict[str, object] = {
        "compositor": meta.compositor,
        "source": meta.source,
        "upstream_package": meta.upstream_package,
        "custom_package_name": meta.custom_package_name,
        "upstream_pkgver": version.upstream_pkgver,
        "upstream_pkgrel": version.upstream_pkgrel,
        "custom_pkgver": version.custom_pkgver,
        "pkgrel": version.pkgrel,
        "full_version": version.full_version,
        "output_package": str(output_pkg.relative_to(repo_root)),
        "sha256": validation["sha256"],
        "skipped": False,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest