from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

from packers.core.release import format_release_tag, is_version_released, publish_github_release


def _vercmp_key(ver: str) -> list[tuple[int, str]]:
    parts: list[tuple[int, str]] = []
    for token in re.split(r"[^0-9A-Za-z]+", ver):
        if not token:
            continue
        if token.isdigit():
            parts.append((0, f"{int(token):012d}"))
        else:
            parts.append((1, token))
    return parts


def _pick_latest_version(versions: list[str]) -> str:
    if not versions:
        return ""
    vercmp_bin = shutil.which("vercmp")
    best = versions[0]
    for cand in versions[1:]:
        if vercmp_bin:
            proc = subprocess.run([vercmp_bin, cand, best], capture_output=True, text=True, check=False)
            if proc.returncode == 0:
                try:
                    if int(proc.stdout.strip()) > 0:
                        best = cand
                    continue
                except ValueError:
                    pass
        if _vercmp_key(cand) > _vercmp_key(best):
            best = cand
    return best


def _detect_cached_version(repo_root: Path, compositor: str, upstream_pkg: str) -> str:
    manifest_path = repo_root / "sources" / compositor / "builder" / "metadata" / "build-manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            ver = str(manifest.get("full_version") or "").strip()
            if ver:
                return ver
        except (OSError, json.JSONDecodeError):
            pass

    cache_dirs = [
        repo_root / "sources" / compositor / "builder" / ".cache",
        Path(f"/tmp/pkg-cache-{compositor}"),
    ]
    pattern = re.compile(
        rf"^{re.escape(upstream_pkg)}-(.+?-[^-]+)-[^-]+\.pkg\.tar\.(?:zst|xz|gz|bz2|lz4|lzo)$"
    )
    matches: list[str] = []
    for cache_dir in cache_dirs:
        if not cache_dir.exists() or not cache_dir.is_dir():
            continue
        for item in cache_dir.iterdir():
            if not item.is_file() or item.name.endswith(".sig"):
                continue
            m = pattern.match(item.name)
            if m:
                matches.append(m.group(1))
    return _pick_latest_version(matches)


def _write_github_output(payload: dict[str, str]) -> None:
    gh_out = os.environ.get("GITHUB_OUTPUT")
    if not gh_out:
        print(json.dumps(payload, indent=2))
        return
    with open(gh_out, "a", encoding="utf-8") as handle:
        for key, value in payload.items():
            delimiter = f"EOF_{uuid.uuid4().hex}"
            handle.write(f"{key}<<{delimiter}\n{value}\n{delimiter}\n")


def cmd_check(args: argparse.Namespace, repo_root: Path) -> int:
    meta_path = repo_root / "sources" / args.compositor / "metadata.json"
    if not meta_path.exists():
        raise FileNotFoundError(f"metadata.json not found for compositor '{args.compositor}' at {meta_path}")

    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    upstream_pkg = str(meta["upstream_package"])

    full_version = _detect_cached_version(repo_root, args.compositor, upstream_pkg)
    tag_name = format_release_tag(args.compositor, full_version) if full_version else ""
    released = is_version_released(args.compositor, full_version, repo_root=repo_root) if full_version else False
    skip = "true" if (released and not args.force) else "false"

    _write_github_output(
        {
            "full_version": full_version,
            "tag_name": tag_name,
            "skip": skip,
        }
    )
    return 0


def cmd_publish(args: argparse.Namespace, repo_root: Path) -> int:
    tag_name = publish_github_release(args.compositor, repo_root, force=args.force)
    print(f"Published release: {tag_name}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage GitHub releases for repacked packages.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    check_parser = subparsers.add_parser("check", help="Check if current version is already released")
    check_parser.add_argument("--compositor", required=True, help="Compositor name under sources/")
    check_parser.add_argument("--force", action="store_true", help="Do not skip even if released")

    pub_parser = subparsers.add_parser("publish", help="Create GitHub release from build-manifest.json")
    pub_parser.add_argument("--compositor", required=True, help="Compositor name under sources/")
    pub_parser.add_argument("--force", action="store_true", help="Replace existing release if tag exists")

    args = parser.parse_args()
    repo_root = Path(__file__).resolve().parent.parent

    if args.command == "check":
        return cmd_check(args, repo_root)
    if args.command == "publish":
        return cmd_publish(args, repo_root)
    return 1


if __name__ == "__main__":
    sys.exit(main())