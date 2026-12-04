from __future__ import annotations

import hashlib
import os
import subprocess
import time
from pathlib import Path

from packers.core.metadata import CompositorMetadata
from packers.core.versioning import PackageVersion


def _calc_installed_size(staging_dir: Path) -> int:
    total = 0
    for root, _, files in os.walk(staging_dir):
        for name in files:
            if name in {".PKGINFO", ".MTREE", ".BUILDINFO", ".INSTALL"}:
                continue
            p = Path(root) / name
            if p.is_symlink():
                continue
            total += p.stat().st_size
    return total


def write_pkginfo(staging_dir: Path, meta: CompositorMetadata, version: PackageVersion) -> Path:
    pkginfo_path = staging_dir / ".PKGINFO"
    installed_size = _calc_installed_size(staging_dir)
    builddate = int(time.time())

    lines = [
        f"pkgname = {meta.custom_package_name}",
        f"pkgbase = {meta.custom_package_name}",
        "xdata = pkgtype=pkg",
        f"pkgver = {version.full_version}",
        f"pkgdesc = {meta.pkgdesc}",
        f"url = {meta.url}",
        f"builddate = {builddate}",
        "packager = Repackager <noreply@example.local>",
        f"size = {installed_size}",
        f"arch = {meta.arch[0]}",
    ]

    for lic in meta.license:
        lines.append(f"license = {lic}")
    for item in meta.replaces:
        lines.append(f"replaces = {item}")
    for item in meta.conflicts:
        lines.append(f"conflict = {item}")
    for item in meta.provides:
        lines.append(f"provides = {item}")
    for item in meta.depends:
        lines.append(f"depend = {item}")
    for item in meta.optdepends:
        lines.append(f"optdepend = {item}")

    pkginfo_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return pkginfo_path


def write_mtree(staging_dir: Path, log_file: Path) -> Path:
    mtree_path = staging_dir / ".MTREE"
    entries = []
    for root, dirs, files in os.walk(staging_dir):
        dirs.sort()
        files.sort()
        rel_root = Path(root).relative_to(staging_dir)
        for name in files:
            if name == ".MTREE":
                continue
            full_path = Path(root) / name
            rel_path = f"./{rel_root / name}" if str(rel_root) != "." else f"./{name}"
            st = full_path.lstat()
            mode = oct(st.st_mode & 0o7777)[2:]
            uid = st.st_uid
            gid = st.st_gid
            if full_path.is_symlink():
                link_target = os.readlink(full_path)
                entries.append(
                    f"{rel_path} type=link uid={uid} gid={gid} mode={mode} time={int(st.st_mtime)}.0 link={link_target}"
                )
            else:
                data = full_path.read_bytes()
                sha256 = hashlib.sha256(data).hexdigest()
                md5 = hashlib.md5(data).hexdigest()
                entries.append(
                    f"{rel_path} type=file uid={uid} gid={gid} mode={mode} "
                    f"time={int(st.st_mtime)}.0 size={st.st_size} md5digest={md5} sha256digest={sha256}"
                )

    mtree_content = "#mtree\n" + "\n".join(entries) + "\n"
    mtree_path.write_bytes(mtree_content.encode("utf-8"))

    gz_path = staging_dir / ".MTREE.gz"
    cmd = ["gzip", "-n", "-f", "-c", str(mtree_path)]
    proc = subprocess.run(cmd, capture_output=True, check=False)
    with log_file.open("a", encoding="utf-8") as log:
        log.write(f"[mtree] wrote {len(entries)} entries\n")
    if proc.returncode == 0:
        gz_path.write_bytes(proc.stdout)
        mtree_path.unlink(missing_ok=True)
        gz_path.rename(mtree_path)
    return mtree_path


def generate_pkgbuild(
    builder_dir: Path,
    meta: CompositorMetadata,
    version: PackageVersion,
) -> Path:
    def _fmt_array(items: list[str]) -> str:
        return " ".join(f'"{x}"' for x in items)

    pkgbuild_path = builder_dir / "PKGBUILD"
    content = f"""# Maintainer: Automated Repackager
pkgname={meta.custom_package_name}
pkgver={version.custom_pkgver.replace('-', '_')}
pkgrel={version.pkgrel}
pkgdesc="{meta.pkgdesc}"
arch=({_fmt_array(meta.arch)})
url="{meta.url}"
license=({_fmt_array(meta.license)})
provides=({_fmt_array(meta.provides)})
conflicts=({_fmt_array(meta.conflicts)})
replaces=({_fmt_array(meta.replaces)})
depends=({_fmt_array(meta.depends)})
optdepends=({_fmt_array(meta.optdepends)})

package() {{
  local staging_dir="${{srcdir}}/../package"
  if [ ! -d "${{staging_dir}}" ]; then
    staging_dir="{builder_dir}/package"
  fi
  cp -a "${{staging_dir}}/." "${{pkgdir}}/"
  rm -f "${{pkgdir}}/.PKGINFO" "${{pkgdir}}/.MTREE" "${{pkgdir}}/.BUILDINFO" "${{pkgdir}}/.INSTALL"
}}
"""
    pkgbuild_path.write_text(content, encoding="utf-8")
    return pkgbuild_path