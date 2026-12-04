from __future__ import annotations

import re
import shutil
import subprocess
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ARCH_MIRROR_REPOS = [
    "https://geo.mirror.pkgbuild.com/extra/os/x86_64/",
    "https://geo.mirror.pkgbuild.com/core/os/x86_64/",
]


class _HrefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            for key, val in attrs:
                if key.lower() == "href" and val:
                    self.hrefs.append(val)


def _extract_pkg_fullver(filename: str, package_name: str) -> str:
    match = re.match(
        rf"^{re.escape(package_name)}-([0-9][^/]*?)-[^-]+\.pkg\.tar\.(?:zst|xz|gz|bz2|lz4|lzo)$",
        filename,
    )
    return match.group(1) if match else filename


def _fallback_ver_tuple(ver: str) -> list[tuple[int, str]]:
    parts: list[tuple[int, str]] = []
    for token in re.split(r"[^0-9A-Za-z]+", ver):
        if not token:
            continue
        if token.isdigit():
            parts.append((0, f"{int(token):012d}"))
        else:
            parts.append((1, token))
    return parts


def _compare_versions(ver_a: str, ver_b: str) -> int:
    vercmp_bin = shutil.which("vercmp")
    if vercmp_bin:
        proc = subprocess.run([vercmp_bin, ver_a, ver_b], capture_output=True, text=True, check=False)
        if proc.returncode == 0:
            try:
                return int(proc.stdout.strip())
            except ValueError:
                pass
    key_a = _fallback_ver_tuple(ver_a)
    key_b = _fallback_ver_tuple(ver_b)
    if key_a == key_b:
        return 0
    return -1 if key_a < key_b else 1


def _pick_latest_archive(candidates: list[Path], package_name: str) -> Path:
    best = candidates[0]
    best_ver = _extract_pkg_fullver(best.name, package_name)
    for item in candidates[1:]:
        item_ver = _extract_pkg_fullver(item.name, package_name)
        cmp = _compare_versions(item_ver, best_ver)
        if cmp > 0 or (cmp == 0 and item.name > best.name):
            best = item
            best_ver = item_ver
    return best


def _download_via_pacman(package_name: str, cache_dir: Path, log_file: Path) -> bool:
    pacman_bin = shutil.which("pacman")
    if not pacman_bin:
        return False

    cmd = [pacman_bin, "-Sw", "--noconfirm", "--cachedir", str(cache_dir), package_name]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"$ {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}\n")
    if proc.returncode != 0:
        raise RuntimeError(f"Failed to download {package_name} via pacman: {proc.stderr}")
    return True


def _download_via_mirror(package_name: str, cache_dir: Path, log_file: Path) -> Path:
    pattern = re.compile(
        rf"^{re.escape(package_name)}-([0-9][^/]*?)-[^-]+\.pkg\.tar\.(?:zst|xz|gz|bz2|lz4|lzo)$"
    )
    matched_urls: list[tuple[str, str, str]] = []

    for repo_url in ARCH_MIRROR_REPOS:
        try:
            with urllib.request.urlopen(repo_url, timeout=30) as resp:
                html = resp.read().decode("utf-8", errors="replace")
        except Exception as exc:
            with log_file.open("a", encoding="utf-8") as f:
                f.write(f"[downloader] mirror fetch failed ({repo_url}): {exc}\n")
            continue

        parser = _HrefParser()
        parser.feed(html)
        for href in parser.hrefs:
            fname = href.split("/")[-1]
            if fname.endswith(".sig"):
                continue
            m = pattern.match(fname)
            if m:
                matched_urls.append((m.group(1), fname, f"{repo_url.rstrip('/')}/{fname}"))

    if not matched_urls:
        raise FileNotFoundError(
            f"No upstream package found on mirrors for '{package_name}' (and 'pacman' is not installed)"
        )

    best_ver, best_name, best_url = matched_urls[0]
    for ver, fname, url in matched_urls[1:]:
        cmp = _compare_versions(ver, best_ver)
        if cmp > 0 or (cmp == 0 and fname > best_name):
            best_ver, best_name, best_url = ver, fname, url

    target_path = cache_dir / best_name
    with urllib.request.urlopen(best_url, timeout=120) as resp:
        target_path.write_bytes(resp.read())

    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"[downloader] downloaded from mirror: {best_url} -> {target_path.name}\n")
    return target_path


def download_upstream_package(
    package_name: str,
    cache_dir: Path,
    log_file: Path,
) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    log_file.parent.mkdir(parents=True, exist_ok=True)

    used_pacman = _download_via_pacman(package_name, cache_dir, log_file)
    if not used_pacman:
        with log_file.open("a", encoding="utf-8") as f:
            f.write("[downloader] 'pacman' not found, using Arch mirror fallback\n")
        _download_via_mirror(package_name, cache_dir, log_file)

    pattern = re.compile(
        rf"^{re.escape(package_name)}-[0-9].*\.pkg\.tar\.(?:zst|xz|gz|bz2|lz4|lzo)$"
    )
    candidates = [
        p
        for p in cache_dir.iterdir()
        if p.is_file() and not p.name.endswith(".sig") and pattern.match(p.name)
    ]
    if not candidates:
        raise FileNotFoundError(f"No downloaded package archive found for {package_name}")

    selected = _pick_latest_archive(candidates, package_name)
    with log_file.open("a", encoding="utf-8") as f:
        f.write(f"[downloader] selected archive: {selected.name}\n")
    return selected