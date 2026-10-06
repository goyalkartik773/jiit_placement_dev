"""Reproduce the watcher's discovery path exactly, read-only.

Runs the same ImapClient + group_query + iter_unseen_ids the live watcher
uses, so we can see what IT sees instead of what a hand-written SEARCH sees.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import load_settings
from app.gmail.imap_client import ImapClient
from app.services.sync_service import group_query


def main() -> int:
    settings = load_settings()
    cfg = settings.gmail
    print(f"imap_mailbox     = {cfg.imap_mailbox!r}")
    print(f"source_groups    = {cfg.source_groups}")
    print(f"page_size        = {cfg.page_size}")
    print(f"reconcile_max    = {cfg.imap_reconcile_max_results}")

    client = ImapClient(cfg)
    try:
        for group in cfg.source_groups:
            q = group_query(group)
            ids = list(
                client.iter_unseen_ids(q, page_size=cfg.page_size, max_results=cfg.page_size)
            )
            print(f"  {group}: query={q!r} -> unseen ids {ids}")
    finally:
        try:
            client.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
