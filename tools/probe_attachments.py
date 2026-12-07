"""Report how MCAS delivers announcement attachments (sizes and field names only).

    python3 tools/probe_attachments.py you@example.com

Asks for your password in the terminal and never stores it. Prints no
message text or file contents.
"""
from __future__ import annotations

import asyncio
import base64
import getpass
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_inbox import api  # noqa: E402  (sets up the module imports)

import aiohttp  # noqa: E402

KNOWN = {"AnnouncementID", "FileName", "AttachmentsType"}
MAGIC = {b"%PDF": "pdf", b"\x89PNG": "png", b"\xff\xd8\xff": "jpg", b"PK\x03\x04": "zip/docx", b"\xd0\xcf\x11\xe0": "doc"}


def _kind(blob: bytes) -> str:
    return next((name for magic, name in MAGIC.items() if blob.startswith(magic)), "unknown")


async def probe_get_file(session, client, rows) -> None:
    """Try the website's getFile address for a few attachments; report shape only."""
    headers = {
        "Authorization": f"Bearer {client._token.access_token}",
        "SchoolID": client.school_id,
        "ContactID": client.contact_id,
        "ProxyType": "mcas",
        "User-Agent": api.USER_AGENT,
    }
    for row in rows[:3]:
        for label, ident in (
            ("attachment id", row.get("AnnouncementAttachmentID")),
            ("announcement id", row.get("AnnouncementID")),
        ):
            url = f"{api.API_BASE}/api/v1/mcas/announcements/getFile/{ident}"
            async with session.get(url, headers=headers) as resp:
                body = await resp.read()
                ctype = resp.headers.get("Content-Type", "")
            shape = _kind(body)
            if shape == "unknown" and body[:1] in (b"{", b"[", b'"'):
                import json as _json
                try:
                    data = _json.loads(body)
                except ValueError:
                    data = None
                if isinstance(data, str):
                    shape = "json string -> " + _kind(base64.b64decode(data[:4096] + "=" * (-len(data[:4096]) % 4)))
                elif isinstance(data, dict):
                    shape = "json object keys " + str(sorted(data)[:8])
                elif isinstance(data, list):
                    shape = f"json list of {len(data)}" + (" keys " + str(sorted(data[0])[:8]) if data and isinstance(data[0], dict) else "")
            name_ext = str(row.get("FileName", "")).rsplit(".", 1)[-1].lower()
            print(f"  getFile by {label}: HTTP {resp.status}, {ctype or '-'}, {len(body)} bytes, {shape} (file is .{name_ext})")


async def main(email: str) -> int:
    password = getpass.getpass("MCAS password: ")
    async with aiohttp.ClientSession() as session:
        for contact in await api.MCASClient.async_discover_school_contacts(session, email):
            client = api.MCASClient(
                session,
                school_id=contact.school_id,
                contact_id=contact.contact_id,
                username=email,
                password=password,
            )
            user_id = await client.async_get_user_id()
            students = set()
            for record in await client.async_get_users():
                listed = record.get("Students")
                for row in listed if isinstance(listed, list) else [record]:
                    if isinstance(row, dict) and (row.get("StudentID") or row.get("ID")):
                        students.add(str(row.get("StudentID") or row.get("ID")))
            started = time.monotonic()
            payload = await client.async_get_announcements(user_id, sorted(students))
            took = time.monotonic() - started
            rows = payload.get("Table1") or []
            fields = sorted({k for r in rows for k in r} - KNOWN)
            print(f"announcements request: {took:.1f}s, {len(payload.get('Table') or [])} announcements, {len(rows)} attachments")
            print(f"  extra attachment fields: {fields}")
            total = 0
            kinds: dict[str, int] = {}
            biggest = 0
            for row in rows:
                for field in fields:
                    value = row.get(field)
                    if isinstance(value, str) and len(value) > 100:
                        try:
                            blob = base64.b64decode(value[:4096] + "=" * (-len(value[:4096]) % 4))
                        except ValueError:
                            continue
                        size = len(value) * 3 // 4
                        total += size
                        biggest = max(biggest, size)
                        kind = _kind(blob)
                        kinds[kind] = kinds.get(kind, 0) + 1
            print(f"  embedded files: {sum(kinds.values())}, types {kinds}")
            print(f"  total {total / 1e6:.1f} MB, largest {biggest / 1e6:.2f} MB")
            print(f"  AttachmentsType values: {sorted({str(r.get('AttachmentsType')) for r in rows})[:8]}")
            await probe_get_file(session, client, rows)
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
