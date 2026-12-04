from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class PackageVersion:
    upstream_pkgver: str
    custom_pkgver: str
    pkgrel: str

    @property
    def full_version(self) -> str:
        return f"{self.custom_pkgver}-{self.pkgrel}"


def parse_upstream_version(archive_name: str, package_name: str) -> str:
    match = re.match(rf"^{re.escape(package_name)}-(.+?)-([^-]+)-[^-]+\.pkg\.tar\..+$", archive_name)
    if not match:
        raise ValueError(f"Cannot parse upstream version from archive: {archive_name}")
    return match.group(1)


def build_version(archive_name: str, package_name: str, suffix: str, pkgrel: str) -> PackageVersion:
    upstream_ver = parse_upstream_version(archive_name, package_name)
    clean_suffix = suffix.strip().lstrip("+-_")
    custom_ver = f"{upstream_ver}+{clean_suffix}" if clean_suffix else upstream_ver
    return PackageVersion(
        upstream_pkgver=upstream_ver,
        custom_pkgver=custom_ver,
        pkgrel=pkgrel,
    )