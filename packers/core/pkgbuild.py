from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from packers.core.metadata import CompositorMetadata
from packers.core.versioning import PackageVersion


def _format_bash_value(value: Any) -> str:
    if isinstance(value, list):
        items = " ".join(f'"{str(v).replace(chr(34), chr(92) + chr(34))}"' for v in value)
        return f"({items})"
    if isinstance(value, bool):
        return "1" if value else "0"
    escaped = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _apply_pkgbuild_vars(content: str, assignments: dict[str, Any]) -> str:
    updated = content
    for key, val in assignments.items():
        rendered = f"{key}={_format_bash_value(val)}"
        pattern = re.compile(rf"^\s*{re.escape(key)}=\(.*?\)|^\s*{re.escape(key)}=.*$", re.MULTILINE)
        if pattern.search(updated):
            updated = pattern.sub(rendered, updated, count=1)
        else:
            updated = f"{rendered}\n{updated}"
    return updated


def generate_pkgbuild(
    builder_dir: Path,
    meta: CompositorMetadata,
    version: PackageVersion,
    source_dir: Path | None = None,
) -> Path:
    pkgbuild_out = builder_dir / "PKGBUILD"
    attrs = meta.effective_pkg_attrs()

    assignments: dict[str, Any] = {
        "pkgname": meta.custom_package_name,
        "pkgver": version.custom_pkgver,
        "pkgrel": version.pkgrel,
        "arch": meta.arch,
        **attrs,
    }

    custom_pkgbuild_path: Path | None = None
    if source_dir is not None and meta.pkgbuild.enabled:
        candidate = source_dir / meta.pkgbuild.source
        if not candidate.exists():
            raise FileNotFoundError(f"Custom PKGBUILD not found at {candidate}")
        custom_pkgbuild_path = candidate

    if custom_pkgbuild_path is not None:
        raw_content = custom_pkgbuild_path.read_text(encoding="utf-8")
        rendered = _apply_pkgbuild_vars(raw_content, assignments)
        pkgbuild_out.write_text(rendered, encoding="utf-8")
        return pkgbuild_out

    pkgdesc = str(attrs.get("pkgdesc") or f"Repacked {meta.upstream_package} ({meta.compositor})")
    url = str(attrs.get("url") or "https://archlinux.org/")
    licenses = attrs.get("license") or ["custom"]

    lines = [
        f"# Generated for {meta.compositor}",
        f'pkgname="{meta.custom_package_name}"',
        f'pkgver="{version.custom_pkgver}"',
        f'pkgrel="{version.pkgrel}"',
        f'pkgdesc="{pkgdesc.replace(chr(34), chr(92) + chr(34))}"',
        f'arch=({" ".join(f"{a!r}" for a in meta.arch)})',
        f'url="{url.replace(chr(34), chr(92) + chr(34))}"',
        f"license={_format_bash_value(licenses)}",
    ]

    for extra_key in ("provides", "conflicts", "replaces", "depends", "optdepends"):
        if attrs.get(extra_key):
            lines.append(f"{extra_key}={_format_bash_value(attrs[extra_key])}")

    lines.extend([
        "",
        "package() {",
        '  bsdtar -xf "${srcdir}/package.tar.zst" -C "${pkgdir}"',
        "}",
    ])
    pkgbuild_out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pkgbuild_out


def write_pkginfo(staging_dir: Path, meta: CompositorMetadata, version: PackageVersion) -> Path:
    pkginfo_path = staging_dir / ".PKGINFO"
    existing_lines: list[str] = []
    if pkginfo_path.exists():
        existing_lines = pkginfo_path.read_text(encoding="utf-8", errors="replace").splitlines()

    attrs = meta.effective_pkg_attrs()
    skip_keys = {"pkgname", "pkgver", "arch"}
    for key in attrs:
        normalized = key.rstrip("s") if key in {"depends", "optdepends"} else key
        skip_keys.add(normalized)

    filtered = [
        line for line in existing_lines
        if not any(line.startswith(f"{k} = ") for k in skip_keys)
    ]

    header = [
        f"pkgname = {meta.custom_package_name}",
        f"pkgver = {version.full_version}",
        f"arch = {meta.arch[0]}",
    ]

    attr_lines: list[str] = []
    for key, val in attrs.items():
        if key in {"pkgdesc", "url"} and isinstance(val, (str, int, float)):
            attr_lines.append(f"{key} = {val}")
        elif key in {"license", "provides", "conflicts", "replaces"} and isinstance(val, list):
            for item in val:
                attr_lines.append(f"{key} = {item}")
        elif key in {"depends", "depend"} and isinstance(val, list):
            for item in val:
                attr_lines.append(f"depend = {item}")
        elif key in {"optdepends", "optdepend"} and isinstance(val, list):
            for item in val:
                attr_lines.append(f"optdepend = {item}")

    pkginfo_path.write_text("\n".join(header + attr_lines + filtered) + "\n", encoding="utf-8")
    return pkginfo_path


def write_mtree(staging_dir: Path, log_file: Path) -> Path:
    mtree_path = staging_dir / ".MTREE"
    cmd = [
        "bsdtar",
        "-czf",
        str(mtree_path),
        "--format=mtree",
        "--options=!all,type,time,size,md5,sha256,link",
        "-C",
        str(staging_dir),
        ".",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    with log_file.open("a", encoding="utf-8") as log:
        log.write(f"$ {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}\n")
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to generate .MTREE: {proc.stderr}")
    return mtree_path