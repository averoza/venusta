from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from packers.core.notifier import (
    format_action_summary,
    format_build_notification,
    send_telegram_message,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Send repack status notification to Telegram.")
    parser.add_argument("--compositor", required=True, help="Compositor name under sources/")
    parser.add_argument(
        "--status",
        required=True,
        choices=["success", "skipped", "failure"],
        help="Build outcome status",
    )
    parser.add_argument(
        "--notify-on-skip",
        action="store_true",
        help="Send Telegram notification even when build is skipped",
    )
    args = parser.parse_args()

    if args.status == "skipped" and not args.notify_on_skip:
        print(f"[notify] skipped notification for '{args.compositor}' (status=skipped)")
        return 0

    repo_root = Path(__file__).resolve().parent.parent
    repo_slug = os.environ.get("GITHUB_REPOSITORY", "")
    run_id = os.environ.get("GITHUB_RUN_ID", "")

    summary = format_action_summary(
        compositor=args.compositor,
        status=args.status,
        repo_root=repo_root,
        repo_slug=repo_slug,
        run_id=run_id,
    )
    print(summary)

    message = format_build_notification(
        compositor=args.compositor,
        status=args.status,
        repo_root=repo_root,
        repo_slug=repo_slug,
        run_id=run_id,
    )
    results = send_telegram_message(message)
    ok_count = sum(1 for ok in results.values() if ok)
    print(f"[notify] telegram sent={ok_count}/{len(results)} status={args.status}")
    return 0


if __name__ == "__main__":
    sys.exit(main())