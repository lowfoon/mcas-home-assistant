"""Check that the inbox and announcements calls work for your MCAS account.

Run it yourself; it asks for your password in the terminal and never stores it.
It prints only counts and field names, not message contents:

    python3 -m pip install --user aiohttp
    python3 tools/check_inbox.py you@example.com
"""
from __future__ import annotations

import asyncio
import dataclasses
import getpass
import importlib
import pathlib
import sys
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]

if sys.version_info < (3, 10):  # api.py uses dataclass(slots=True)
    _dataclass = dataclasses.dataclass

    def _no_slots(*args, **kwargs):
        kwargs.pop("slots", None)
        return _dataclass(*args, **kwargs)

    dataclasses.dataclass = _no_slots

# Import api.py and messages.py without the Home Assistant parts of the package.
_pkg = types.ModuleType("mcas")
_pkg.__path__ = [str(ROOT / "custom_components" / "mcas")]
sys.modules["mcas"] = _pkg
api = importlib.import_module("mcas.api")
messages = importlib.import_module("mcas.messages")

import aiohttp  # noqa: E402


async def main(email: str) -> int:
    password = getpass.getpass("MCAS password: ")
    async with aiohttp.ClientSession() as session:
        contacts = await api.MCASClient.async_discover_school_contacts(session, email)
        if not contacts:
            print("No MCAS school contacts found for that email.")
            return 1
        ok = True
        for n, contact in enumerate(contacts, 1):
            client = api.MCASClient(
                session,
                school_id=contact.school_id,
                contact_id=contact.contact_id,
                username=email,
                password=password,
            )
            await client.authenticate()
            print(f"Account {n}: signed in")
            user_id = await client.async_get_user_id()
            print(f"  user ID found: {bool(user_id)}")
            if not user_id:
                ok = False
                continue
            # Same rule as config_flow._extract_children: a user record's
            # Students list (IDs in "ID") wins over its single default StudentID.
            students_set = set()
            for record in await client.async_get_users():
                listed = record.get("Students")
                rows = listed if isinstance(listed, list) else [record]
                for row in rows:
                    if isinstance(row, dict) and (row.get("StudentID") or row.get("ID")):
                        students_set.add(str(row.get("StudentID") or row.get("ID")))
            students = sorted(students_set)
            print(f"  students: {len(students)}")
            for label, call, normalise in (
                ("messages", client.async_get_messages(user_id), messages.normalise_messages),
                (
                    "announcements",
                    client.async_get_announcements(user_id, students),
                    messages.normalise_announcements,
                ),
            ):
                try:
                    payload = await call
                except Exception as err:  # report and carry on
                    print(f"  {label}: FAILED ({type(err).__name__} {getattr(err, 'status', '')})")
                    ok = False
                    continue
                items = normalise(payload)
                unread = sum(1 for i in items if not i["read"])
                fields = sorted(payload.get("Table", [{}])[0].keys()) if items else []
                print(f"  {label}: {len(items)} total, {unread} unread; fields: {', '.join(fields)}")
        return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
