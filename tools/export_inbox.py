"""Export your MCAS messages and announcements to a local JSON file.

Used to design and test notification filter rules against real data. Run it
yourself; it asks for your password in the terminal and never stores it:

    python3 tools/export_inbox.py you@example.com

Writes local/inbox_export.json (the local/ folder is git-ignored). Each
announcement records which children it was sent for.
"""
from __future__ import annotations

import asyncio
import getpass
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from check_inbox import api, messages  # noqa: E402  (sets up the module imports)

import aiohttp  # noqa: E402

OUT = pathlib.Path(__file__).resolve().parents[1] / "local" / "inbox_export.json"


def _children(users: list[dict]) -> dict[str, str]:
    found: dict[str, str] = {}
    for record in users:
        listed = record.get("Students")
        for row in listed if isinstance(listed, list) else [record]:
            if not isinstance(row, dict):
                continue
            sid = row.get("StudentID") or row.get("ID")
            if sid:
                name = row.get("PreferredFirstName") or row.get("FirstName") or f"Student {sid}"
                found[str(sid)] = str(name)
    return found


async def main(email: str) -> int:
    password = getpass.getpass("MCAS password: ")
    export: dict = {"messages": [], "announcements": []}
    async with aiohttp.ClientSession() as session:
        contacts = await api.MCASClient.async_discover_school_contacts(session, email)
        for contact in contacts:
            client = api.MCASClient(
                session,
                school_id=contact.school_id,
                contact_id=contact.contact_id,
                username=email,
                password=password,
            )
            user_id = await client.async_get_user_id()
            if not user_id:
                continue
            children = _children(await client.async_get_users())
            export["messages"] += messages.normalise_messages(await client.async_get_messages(user_id))
            combined = messages.normalise_announcements(
                await client.async_get_announcements(user_id, list(children))
            )
            sent_to: dict[int, list[str]] = {}
            for sid, name in children.items():
                for item in messages.normalise_announcements(
                    await client.async_get_announcements(user_id, [sid])
                ):
                    sent_to.setdefault(item["id"], []).append(name)
            for item in combined:
                item["children"] = sent_to.get(item["id"], [])
            export["announcements"] += combined
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(export, indent=1, ensure_ascii=False))
    print(
        f"Wrote {len(export['messages'])} messages and "
        f"{len(export['announcements'])} announcements to {OUT}"
    )
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
