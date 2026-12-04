from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class CompositorMetadata:
    compositor: str
    upstream_package: str
    custom_package_name: str
    pkgver_suffix: str = "custom1"
    pkgrel: str = "1"
    arch: list[str] = field(default_factory=lambda: ["x86_64"])
    pkgdesc: str = ""
    url: str = ""
    license: list[str] = field(default_factory=lambda: ["custom"])
    provides: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    replaces: list[str] = field(default_factory=list)
    depends: list[str] = field(default_factory=list)
    optdepends: list[str] = field(default_factory=list)
    binary_renames: dict[str, str] = field(default_factory=dict)
    service_renames: dict[str, str] = field(default_factory=dict)
    asset_mappings: dict[str, str] = field(default_factory=dict)
    config_mappings: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "CompositorMetadata":
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            compositor=data["compositor"],
            upstream_package=data["upstream_package"],
            custom_package_name=data["custom_package_name"],
            pkgver_suffix=data.get("pkgver_suffix", "custom1"),
            pkgrel=str(data.get("pkgrel", "1")),
            arch=data.get("arch", ["x86_64"]),
            pkgdesc=data.get("pkgdesc", f"Repackaged {data['upstream_package']}"),
            url=data.get("url", ""),
            license=data.get("license", ["custom"]),
            provides=data.get("provides", []),
            conflicts=data.get("conflicts", []),
            replaces=data.get("replaces", []),
            depends=data.get("depends", []),
            optdepends=data.get("optdepends", []),
            binary_renames=data.get("binary_renames", {}),
            service_renames=data.get("service_renames", {}),
            asset_mappings=data.get("asset_mappings", {}),
            config_mappings=data.get("config_mappings", {}),
        )