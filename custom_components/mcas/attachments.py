# Copyright (C) 2026 Jeremy Powell
# ARCADIA Integrate MCAS
# SPDX-License-Identifier: GPL-3.0-or-later
# See LICENSE and NOTICE in this integration directory.
#
# Modified: announcement attachments support added in this fork.

"""Download, cache and serve MCAS announcement attachments.

Files are kept under <config>/.mcas_attachments/<entry_id>/<attachment_id>/,
which is outside the public www folder. They are served by an authenticated
Home Assistant view; dashboards get short-lived signed links.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from http import HTTPStatus
import logging
import mimetypes
from pathlib import Path
import re
import shutil
from typing import Any
from urllib.parse import quote

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.components.http.auth import async_sign_path
from homeassistant.core import HomeAssistant
from homeassistant.helpers.http import KEY_HASS

from .const import (
    ATTACHMENT_ANNOUNCEMENT_LIMIT,
    ATTACHMENT_DIR,
    ATTACHMENT_LINK_LIFETIME_HOURS,
    ATTACHMENT_MAX_BYTES,
    ATTACHMENT_URL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

_UNSAFE = re.compile(r"[^A-Za-z0-9._ ()&+-]+")
IMAGE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}
# Only these open in the browser; anything else (HTML, SVG, Office files...)
# is sent as a download so it cannot run in Home Assistant's origin.
INLINE_TYPES = IMAGE_TYPES | {"application/pdf"}


def safe_filename(name: str) -> str:
    """Return a file name with no path parts or awkward characters."""
    base = str(name).replace("\\", "/").rsplit("/", 1)[-1].strip()
    base = _UNSAFE.sub("_", base).strip(" .") or "attachment"
    return base[:120]


@dataclass(frozen=True)
class CachedFile:
    attachment_id: int
    name: str
    path: Path

    @property
    def content_type(self) -> str:
        return mimetypes.guess_type(self.name)[0] or "application/octet-stream"


class AttachmentCache:
    """Attachment files for one config entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.base = Path(hass.config.path(ATTACHMENT_DIR, entry_id))
        self._files: dict[int, CachedFile] = {}
        self._loaded = False
        self._failed: set[int] = set()

    def get(self, attachment_id: int) -> CachedFile | None:
        return self._files.get(attachment_id)

    def _scan(self) -> dict[int, CachedFile]:
        found: dict[int, CachedFile] = {}
        if not self.base.is_dir():
            return found
        for folder in self.base.iterdir():
            if not (folder.is_dir() and folder.name.isdigit()):
                continue
            files = [f for f in folder.iterdir() if f.is_file()]
            if files:
                found[int(folder.name)] = CachedFile(int(folder.name), files[0].name, files[0])
        return found

    def _write(self, attachment_id: int, name: str, data: bytes) -> CachedFile:
        folder = self.base / str(attachment_id)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / safe_filename(name)
        partial = target.with_name(target.name + ".part")
        partial.write_bytes(data)
        partial.replace(target)
        return CachedFile(attachment_id, target.name, target)

    def _remove(self, attachment_ids: list[int]) -> None:
        for attachment_id in attachment_ids:
            shutil.rmtree(self.base / str(attachment_id), ignore_errors=True)

    async def async_sync(
        self,
        downloads: list[tuple[Any, dict[str, Any]]],
        keep: set[int],
        warnings: list[str],
    ) -> None:
        """Download missing files and delete files no longer kept.

        downloads: (client, {"id", "name"}) pairs for the newest announcements.
        keep: every attachment ID that should stay on disk.
        """
        if not self._loaded:
            self._files = await self.hass.async_add_executor_job(self._scan)
            self._loaded = True

        for client, file_info in downloads:
            attachment_id = file_info["id"]
            if attachment_id in self._files or attachment_id in self._failed:
                continue
            try:
                data = await client.async_get_attachment(attachment_id)
            except Exception as err:  # one bad file must not stop the rest
                self._failed.add(attachment_id)
                warnings.append(f"attachment download failed ({type(err).__name__})")
                _LOGGER.warning("MCAS attachment %s could not be downloaded: %s", attachment_id, type(err).__name__)
                continue
            if len(data) > ATTACHMENT_MAX_BYTES:
                self._failed.add(attachment_id)
                _LOGGER.warning("MCAS attachment %s skipped: %d bytes is over the limit", attachment_id, len(data))
                continue
            self._files[attachment_id] = await self.hass.async_add_executor_job(
                self._write, attachment_id, file_info["name"], data
            )

        stale = [attachment_id for attachment_id in self._files if attachment_id not in keep]
        if stale:
            await self.hass.async_add_executor_job(self._remove, stale)
            for attachment_id in stale:
                self._files.pop(attachment_id, None)

    def links(self, files: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Signed, short-lived links for the cached files in an item's list."""
        out = []
        for file_info in files or []:
            cached = self._files.get(file_info.get("id"))
            if cached is None:
                continue
            path = ATTACHMENT_URL.format(
                entry_id=self.entry_id,
                attachment_id=cached.attachment_id,
                filename=quote(cached.name),
            )
            signed = async_sign_path(
                self.hass,
                path,
                timedelta(hours=ATTACHMENT_LINK_LIFETIME_HOURS),
                use_content_user=True,
            )
            # async_sign_path returns the path decoded (raw spaces); encode it
            # again so the link works anywhere. The signature covers the
            # decoded path, so it still matches.
            signed_path, _, query = signed.partition("?")
            out.append(
                {
                    "name": file_info.get("name") or cached.name,
                    "url": quote(signed_path) + ("?" + query if query else ""),
                    "image": cached.content_type in IMAGE_TYPES,
                }
            )
        return out


def downloads_for(client: Any, announcements: list[dict[str, Any]]) -> list[tuple[Any, dict[str, Any]]]:
    """(client, file) pairs for the attachments of the newest announcements."""
    return [
        (client, file_info)
        for item in announcements[:ATTACHMENT_ANNOUNCEMENT_LIMIT]
        for file_info in item.get("files") or []
    ]


class MCASAttachmentView(HomeAssistantView):
    """Serve cached attachments to signed-in users or signed links."""

    url = ATTACHMENT_URL.replace("{attachment_id}", "{attachment_id:\\d+}")
    name = "api:mcas:attachment"
    requires_auth = True

    async def get(
        self, request: web.Request, entry_id: str, attachment_id: str, filename: str
    ) -> web.StreamResponse:
        hass = request.app[KEY_HASS]
        coordinator = hass.data.get(DOMAIN, {}).get(entry_id)
        cache: AttachmentCache | None = getattr(coordinator, "attachments", None)
        cached = cache.get(int(attachment_id)) if cache else None
        if cached is None or cached.name != filename:
            return web.Response(status=HTTPStatus.NOT_FOUND)
        inline = cached.content_type in INLINE_TYPES
        headers = {
            "Content-Type": cached.content_type if inline else "application/octet-stream",
            "Content-Disposition": (
                f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(cached.name)}"
            ),
            "Cache-Control": "private, max-age=3600",
            "X-Content-Type-Options": "nosniff",
        }
        if not inline:
            # Browsers' PDF viewers refuse sandboxed documents, so only
            # downloads get the sandbox.
            headers["Content-Security-Policy"] = "sandbox"
        return web.FileResponse(cached.path, headers=headers)
