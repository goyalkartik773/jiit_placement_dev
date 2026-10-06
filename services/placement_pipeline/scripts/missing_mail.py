r"""Compare today's group mail against the ``emails`` table, and optionally
clear ``\Seen`` on the messages the watcher skipped.

Why this exists: the watcher's normal cycle is deliberately UNSEEN-only
(``UID SEARCH UNSEEN X-GM-RAW "list:<group>"``). A message that some other
client marks read before the next cycle (~65 s) is therefore never discovered,
even though it matches the group query perfectly. Clearing ``\Seen`` puts it
back in front of the very same discovery step - no code path, no business
logic, nothing new: it is exactly the state a brand-new message arrives in.

Read-only unless ``--fix`` is passed.
"""

from __future__ import annotations

import imaplib
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text as sql_text

from app.config import load_settings
from app.db import get_session_factory

FETCH_ATTRS = "(UID X-GM-MSGID FLAGS INTERNALDATE)"
_RE_MSGID = re.compile(r"X-GM-MSGID\s+(\S+)", re.I)
_RE_FLAGS = re.compile(r"FLAGS\s*\(([^)]*)\)", re.I)
_RE_INTERNAL = re.compile(r'INTERNALDATE\s+"([^"]+)"', re.I)

SINCE = sys.argv[1] if len(sys.argv) > 1 else "06-Oct-2026"
FIX = "--fix" in sys.argv


def main() -> int:
    settings = load_settings()
    host = os.environ.get("IMAP_HOST", "imap.gmail.com").strip() or "imap.gmail.com"
    port = int(os.environ.get("IMAP_PORT", "993") or "993")
    user = os.environ.get("IMAP_EMAIL", "").strip()
    secret = os.environ.get("IMAP_APP_PASSWORD", "").strip()
    groups = list(settings.gmail.source_groups)
    if not user or not secret:
        print("[FAIL] IMAP_EMAIL / IMAP_APP_PASSWORD missing")
        return 2

    factory = get_session_factory()
    session = factory()
    try:
        known = {
            str(r).lower()
            for r in session.execute(sql_text("SELECT gmail_message_id FROM emails")).scalars()
        }
    finally:
        session.close()
    print(f"[ -- ] emails table holds {len(known)} ids; mode={'FIX' if FIX else 'report'}")

    conn = imaplib.IMAP4_SSL(host, port, timeout=30)
    conn.login(user, secret)
    conn.select("INBOX", readonly=not FIX)

    missing: list[tuple[str, int, str, str]] = []
    checked = 0
    for group in groups:
        query = f"list:{group.replace('@', '.')}"
        status, data = conn.uid("SEARCH", None, "SINCE", SINCE, "X-GM-RAW", f'"{query}"')
        uids = [u for u in ((data[0] or b"").split() if status == "OK" else [])]
        if not uids:
            continue
        print(f"[ OK ] {group}: {len(uids)} message(s) since {SINCE}")
        for uid in sorted(int(u) for u in uids):
            st, fdata = conn.uid("FETCH", str(uid), FETCH_ATTRS)
            if st != "OK":
                continue
            blob = b" ".join(x for x in (fdata[0] if isinstance(fdata[0], tuple) else [fdata[0]]) if isinstance(x, (bytes, str)))
            text = blob.decode("utf-8", "replace") if isinstance(blob, bytes) else str(blob)
            m = _RE_MSGID.search(text)
            if not m:
                continue
            mid = format(int(m.group(1).strip('"')), "x")
            flags = (_RE_FLAGS.search(text).group(1) if _RE_FLAGS.search(text) else "")
            when = (_RE_INTERNAL.search(text).group(1) if _RE_INTERNAL.search(text) else "-")
            checked += 1
            in_db = mid in known
            mark = "IN-DB " if in_db else "MISSING"
            print(f"  [{mark}] uid={uid} {when[:16]} seen={'Yes' if '\\Seen' in flags else 'No ':3} id={mid[:14]}")
            if not in_db:
                missing.append((mid, uid, flags, when))

    print(f"\n[ -- ] checked {checked}, missing from DB: {len(missing)}")

    if not missing:
        return 0
    if not FIX:
        print("[ -- ] rerun with --fix to clear \\Seen on those uids")
        return 0

    conn.select("INBOX", readonly=False)
    for _mid, uid, flags, when in missing:
        if "\\Seen" not in flags:
            print(f"  uid={uid} already unseen - nothing to do")
            continue
        st, _ = conn.uid("STORE", str(uid), "-FLAGS", "(\\Seen)")
        st2, fdata = conn.uid("FETCH", str(uid), "(FLAGS)")
        print(f"  uid={uid} clear \\Seen -> {st} | now: {fdata}")
    print("[ -- ] next watcher cycle (<= 65 s) will discover them")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
