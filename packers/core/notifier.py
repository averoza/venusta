from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path


def parse_chat_ids(raw_maps: str | list[object] | None = None) -> list[str]:
    source = os.environ.get("TELEGRAM_CHAT_MAPS", "") if raw_maps is None else raw_maps
    if isinstance(source, list):
        items = source
    elif isinstance(source, str):
        text = source.strip()
        if not text:
            return []
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"TELEGRAM_CHAT_MAPS must be a valid JSON array: {exc}") from exc
        if not isinstance(parsed, list):
            raise ValueError("TELEGRAM_CHAT_MAPS must be a JSON array of chat IDs")
        items = parsed
    else:
        return []

    chat_ids: list[str] = []
    for item in items:
        if item is None:
            continue
        chat_id = str(item).strip()
        if chat_id and chat_id not in chat_ids:
            chat_ids.append(chat_id)
    return chat_ids


def send_telegram_message(
    text: str,
    bot_token: str | None = None,
    chat_maps: str | list[object] | None = None,
) -> dict[str, bool]:
    token = (bot_token or os.environ.get("TELEGRAM_BOT_TOKEN", "")).strip()
    chat_ids = parse_chat_ids(chat_maps)
    if not token or not chat_ids:
        return {}

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    results: dict[str, bool] = {}

    for chat_id in chat_ids:
        payload = json.dumps(
            {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                results[chat_id] = 200 <= resp.status < 300
        except urllib.error.URLError as exc:
            print(f"[notifier] Telegram request failed for chat_id={chat_id}: {exc}")
            results[chat_id] = False

    return results


def _load_manifest(compositor: str, repo_root: Path) -> dict[str, object]:
    manifest_path = (
        repo_root / "sources" / compositor / "builder" / "metadata" / "build-manifest.json"
    )
    if not manifest_path.exists():
        return {}
    try:
        return json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def format_build_notification(
    compositor: str,
    status: str,
    repo_root: Path,
    repo_slug: str = "",
    run_id: str = "",
) -> str:
    manifest = _load_manifest(compositor, repo_root)
    pkg_name = str(manifest.get("custom_package_name", compositor))
    full_version = str(manifest.get("full_version", "-"))
    sha256 = str(manifest.get("sha256", ""))

    header_map = {
        "success": "✅ <b>Repack Selesai</b>",
        "skipped": "⏭️ <b>Repack Dilewati (Versi Sama)</b>",
        "failure": "❌ <b>Repack Gagal</b>",
    }
    header = header_map.get(status, f"ℹ️ <b>Status Repack: {status}</b>")

    lines = [
        header,
        f"• <b>Compositor:</b> <code>{compositor}</code>",
        f"• <b>Paket:</b> <code>{pkg_name}</code>",
        f"• <b>Versi:</b> <code>{full_version}</code>",
    ]
    if sha256:
        lines.append(f"• <b>SHA256:</b> <code>{sha256[:16]}...</code>")

    if repo_slug and status == "success" and full_version != "-":
        release_url = f"https://github.com/{repo_slug}/releases/tag/{compositor}/{full_version}"
        lines.append(f"• <b>Release:</b> <a href=\"{release_url}\">{compositor}/{full_version}</a>")
    elif repo_slug and run_id:
        run_url = f"https://github.com/{repo_slug}/actions/runs/{run_id}"
        lines.append(f"• <b>Workflow Log:</b> <a href=\"{run_url}\">Run #{run_id}</a>")

    return "\n".join(lines)


def format_action_summary(
    compositor: str,
    status: str,
    repo_root: Path,
    repo_slug: str = "",
    run_id: str = "",
) -> str:
    manifest = _load_manifest(compositor, repo_root)
    full_version = str(manifest.get("full_version", "-"))
    lines = [f"[notify] compositor={compositor} status={status} version={full_version}"]

    if repo_slug and status == "success" and full_version != "-":
        lines.append(
            f"[notify] release_url=https://github.com/{repo_slug}/releases/tag/{compositor}/{full_version}"
        )
    elif repo_slug and run_id:
        lines.append(f"[notify] workflow_log=https://github.com/{repo_slug}/actions/runs/{run_id}")

    return "\n".join(lines)