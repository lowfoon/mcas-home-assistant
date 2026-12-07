# Copyright (C) 2026 Jeremy Powell
# ARCADIA Integrate MCAS
# SPDX-License-Identifier: GPL-3.0-or-later
# See LICENSE and NOTICE in this integration directory.
#
# Modified: inbox messages and school announcements support added in this fork.

"""Normalise MCAS inbox messages and announcements, and spot new ones."""
from __future__ import annotations

from html import unescape
import re
from typing import Any

_TAG = re.compile(r"<[^>]+>")
_BREAK = re.compile(r"<\s*(br|/p|/div|/li)\s*/?>", re.IGNORECASE)
_SPACES = re.compile(r"[ \t\r\f\v]+")
_BLANK_LINES = re.compile(r"\n{3,}")

# MCAS uses this date for "no event date".
_NO_DATE_PREFIX = "1900-01-01"


def plain_text(value: Any) -> str:
    """Turn an MCAS message body (plain text or simple HTML) into plain text."""
    if not value:
        return ""
    text = _BREAK.sub("\n", str(value))
    text = unescape(_TAG.sub("", text))
    text = "\n".join(_SPACES.sub(" ", line).strip() for line in text.split("\n"))
    return _BLANK_LINES.sub("\n\n", text).strip()


def _as_bool(value: Any) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes"}
    return bool(value)


def _as_int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _rows(payload: Any, table: str = "Table") -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    rows = payload.get(table)
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def normalise_messages(payload: Any) -> list[dict[str, Any]]:
    """Return received inbox messages, newest first."""
    messages = []
    for row in _rows(payload):
        message_id = _as_int(row.get("MessageID"))
        if message_id is None:
            continue
        messages.append(
            {
                "id": message_id,
                "subject": str(row.get("Subject") or "").strip(),
                "sender": str(row.get("Sender") or "").strip(),
                "date": row.get("Date"),
                "read": _as_bool(row.get("IsRead")),
                "from_school": _as_bool(row.get("IsSchoolMessage")),
                "text": plain_text(row.get("Message")),
            }
        )
    messages.sort(key=lambda item: (str(item["date"] or ""), item["id"]), reverse=True)
    return messages


def normalise_announcements(payload: Any) -> list[dict[str, Any]]:
    """Return school announcements, newest first.

    Attachments are listed by name (``attachments``) and, where MCAS gives
    an ID, as ``files`` entries ({"id", "name"}) for downloading.
    """
    attachments: dict[int, list[str]] = {}
    files: dict[int, list[dict[str, Any]]] = {}
    for row in _rows(payload, "Table1"):
        announcement_id = _as_int(row.get("AnnouncementID"))
        name = row.get("FileName")
        if announcement_id is not None and name:
            attachments.setdefault(announcement_id, []).append(str(name))
            attachment_id = _as_int(row.get("AnnouncementAttachmentID"))
            if attachment_id is not None:
                files.setdefault(announcement_id, []).append(
                    {"id": attachment_id, "name": str(name)}
                )

    announcements = []
    for row in _rows(payload):
        announcement_id = _as_int(row.get("AnnouncementID"))
        if announcement_id is None:
            continue
        event_date = row.get("EventDate")
        if isinstance(event_date, str) and event_date.startswith(_NO_DATE_PREFIX):
            event_date = None
        announcements.append(
            {
                "id": announcement_id,
                "title": str(row.get("Title") or "").strip(),
                "sender": str(row.get("From") or "").strip(),
                "date": row.get("Date"),
                "event_date": event_date,
                "type": row.get("AnnouncementType"),
                "read": _as_bool(row.get("IsRead")),
                "text": plain_text(row.get("Message")),
                "attachments": attachments.get(announcement_id, []),
                "files": files.get(announcement_id, []),
            }
        )
    announcements.sort(key=lambda item: (str(item["date"] or ""), item["id"]), reverse=True)
    return announcements


def new_items(
    items: list[dict[str, Any]], last_seen_id: int | None
) -> tuple[list[dict[str, Any]], int | None]:
    """Return the items newer than last_seen_id (oldest first) and the new high-water mark.

    When nothing has been seen before, nothing counts as new: the current
    items become the baseline so a first install does not announce the
    whole history.
    """
    highest = max((item["id"] for item in items), default=last_seen_id)
    if last_seen_id is None:
        return [], highest
    fresh = sorted((item for item in items if item["id"] > last_seen_id), key=lambda i: i["id"])
    if highest is None or highest < last_seen_id:
        highest = last_seen_id
    return fresh, highest
