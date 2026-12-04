from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


def _normalize_str_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [value.strip()]
    return []


def _normalize_mappings(value: Any) -> list[dict[str, str]]:
    mappings: list[dict[str, str]] = []
    if isinstance(value, dict):
        for src, dst in value.items():
            if str(src).strip() and str(dst).strip():
                mappings.append({"source": str(src).strip(), "target": str(dst).strip()})
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and item.get("source") and item.get("target"):
                mappings.append({
                    "source": str(item["source"]).strip(),
                    "target": str(item["target"]).strip(),
                })
    return mappings


@dataclass
class PkgbuildConfig:
    enabled: bool = False
    source: str = "datum/PKGBUILD"
    mode: str = "template"  # "template" | "build"
    overrides: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> PkgbuildConfig:
        if not isinstance(data, dict):
            return cls()
        enabled = bool(data.get("enabled", False))
        source = str(data.get("source", "datum/PKGBUILD")).strip() or "datum/PKGBUILD"
        mode = str(data.get("mode", "template")).strip().lower()
        if mode not in {"template", "build"}:
            raise ValueError(f"Invalid pkgbuild.mode '{mode}': expected 'template' or 'build'")
        overrides_raw = data.get("overrides", {})
        overrides = dict(overrides_raw) if isinstance(overrides_raw, dict) else {}
        return cls(
            enabled=enabled,
            source=source,
            mode=mode,
            overrides=overrides,
        )


@dataclass
class CompositorMetadata:
    compositor: str
    upstream_package: str
    custom_package_name: str
    arch: list[str] = field(default_factory=lambda: ["x86_64"])
    source: str = "repo"  # "repo" | "aur"
    pkgdesc: str = ""
    url: str = ""
    license: list[str] = field(default_factory=list)
    provides: list[str] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    replaces: list[str] = field(default_factory=list)
    depends: list[str] = field(default_factory=list)
    optdepends: list[str] = field(default_factory=list)
    pkgbuild: PkgbuildConfig = field(default_factory=PkgbuildConfig)
    binary_renames: dict[str, str] = field(default_factory=dict)
    service_renames: dict[str, str] = field(default_factory=dict)
    asset_mappings: list[dict[str, str]] = field(default_factory=list)
    config_mappings: list[dict[str, str]] = field(default_factory=list)

    def effective_pkg_attrs(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {}
        if self.pkgdesc:
            attrs["pkgdesc"] = self.pkgdesc
        if self.url:
            attrs["url"] = self.url
        for list_field in ("license", "provides", "conflicts", "replaces", "depends", "optdepends"):
            val = getattr(self, list_field)
            if val:
                attrs[list_field] = val

        for k, v in self.pkgbuild.overrides.items():
            attrs[k] = v
        return attrs

    @classmethod
    def load(cls, meta_path: Path) -> CompositorMetadata:
        raw = json.loads(meta_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError(f"metadata.json must be a JSON object: {meta_path}")

        compositor = str(raw.get("compositor", meta_path.parent.name)).strip()
        upstream_package = str(raw.get("upstream_package", "")).strip()
        if not upstream_package:
            raise ValueError(f"Missing 'upstream_package' in {meta_path}")

        custom_package_name = str(raw.get("custom_package_name", upstream_package)).strip() or upstream_package
        arch = _normalize_str_list(raw.get("arch")) or ["x86_64"]

        source = str(raw.get("source", "repo")).strip().lower()
        if source not in {"repo", "aur"}:
            raise ValueError(f"Invalid 'source' '{source}' in {meta_path}: expected 'repo' or 'aur'")

        pkgbuild = PkgbuildConfig.from_dict(raw.get("pkgbuild"))

        binary_renames = {
            str(k).strip(): str(v).strip()
            for k, v in (raw.get("binary_renames") or {}).items()
            if str(k).strip() and str(v).strip()
        }
        service_renames = {
            str(k).strip(): str(v).strip()
            for k, v in (raw.get("service_renames") or {}).items()
            if str(k).strip() and str(v).strip()
        }

        return cls(
            compositor=compositor,
            upstream_package=upstream_package,
            custom_package_name=custom_package_name,
            arch=arch,
            source=source,
            pkgdesc=str(raw.get("pkgdesc", "")).strip(),
            url=str(raw.get("url", "")).strip(),
            license=_normalize_str_list(raw.get("license")),
            provides=_normalize_str_list(raw.get("provides")),
            conflicts=_normalize_str_list(raw.get("conflicts")),
            replaces=_normalize_str_list(raw.get("replaces")),
            depends=_normalize_str_list(raw.get("depends")),
            optdepends=_normalize_str_list(raw.get("optdepends")),
            pkgbuild=pkgbuild,
            binary_renames=binary_renames,
            service_renames=service_renames,
            asset_mappings=_normalize_mappings(raw.get("asset_mappings")),
            config_mappings=_normalize_mappings(raw.get("config_mappings")),
        )