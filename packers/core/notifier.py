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
        "success": "✅ <b>Package Repack Succeeded</b>",
        "skipped": "⏭️ <b>Package Repack Skipped (Version Unchanged)</b>",
        "failure": "❌ <b>Package Repack Failed</b>",
    }
    header = header_map.get(status, f"ℹ️ <b>Repack Pipeline Status: {html.escape(status)}</b>")

    lines = [
        header,
        f"• <b>Compositor Target:</b> <code>{html.escape(compositor)}</code>",
        f"• <b>Artifact Package:</b> <code>{html.escape(pkg_name)}</code>",
        f"• <b>Package Version:</b> <code>{html.escape(full_version)}</code>",
    ]
    if sha256:
        lines.append(f"• <b>SHA-256 Digest:</b> <code>{html.escape(sha256[:16])}...</code>")

    if repo_slug and status == "success" and full_version != "-":
        release_url = f"https://github.com/{repo_slug}/releases/tag/{compositor}/{full_version}"
        lines.append(
            f"• <b>Release Artifact:</b> <a href=\"{html.escape(release_url, quote=True)}\">{html.escape(compositor)}/{html.escape(full_version)}</a>"
        )
    elif repo_slug and run_id:
        run_url = f"https://github.com/{repo_slug}/actions/runs/{run_id}"
        lines.append(
            f"• <b>CI/CD Execution Log:</b> <a href=\"{html.escape(run_url, quote=True)}\">Run #{html.escape(run_id)}</a>"
        )

    return "\n".join(lines)