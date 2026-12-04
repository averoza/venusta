# sources/niri/scripts/repack.py
from __future__ import annotations

from pathlib import Path


def post_modify(staging_dir: Path, builder_dir: Path, log_file: Path) -> None:
    desktop_file = staging_dir / "usr/share/wayland-sessions/niri.desktop"
    if desktop_file.exists():
        text = desktop_file.read_text(encoding="utf-8")
        updated = text.replace("Exec=niri", "Exec=niri-custom")
        desktop_file.write_text(updated, encoding="utf-8")
        with log_file.open("a", encoding="utf-8") as log:
            log.write("[hook:niri] Updated wayland session Exec command\n")