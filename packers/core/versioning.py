from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PackageVersion:
    upstream_pkgver: str
    upstream_pkgrel: str
    custom_pkgver: str
    pkgrel: str

    @property
    def full_version(self) -> str:
        return f"{self.custom_pkgver}-{self.pkgrel}"


def parse_upstream_version_and_rel(archive_name: str, package_name: str) -> tuple[str, str]:
    # Contoh format nama file Arch: hyprland-0.45.0-2-x86_64.pkg.tar.zst
    match = re.match(
        rf"^{re.escape(package_name)}-(.+?)-([^-]+)-[^-]+\.pkg\.tar\..+$",
        archive_name,
    )
    if not match:
        raise ValueError(f"Cannot parse upstream version and pkgrel from archive: {archive_name}")
    return match.group(1), match.group(2)


def build_version(archive_name: str, package_name: str) -> PackageVersion:
    upstream_ver, upstream_rel = parse_upstream_version_and_rel(archive_name, package_name)
    return PackageVersion(
        upstream_pkgver=upstream_ver,
        upstream_pkgrel=upstream_rel,
        custom_pkgver=upstream_ver,
        pkgrel=upstream_rel,
    )