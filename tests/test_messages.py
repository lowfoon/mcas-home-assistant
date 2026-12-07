"""Tests for the messages fork: normalising, new-item detection and the
coordinator's inbox step. Home Assistant is replaced by small stand-ins so the
tests run on a plain Python install: python3 -m unittest discover tests
"""
from __future__ import annotations

import asyncio
import importlib
import pathlib
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _install_ha_stubs() -> None:
    """Register just enough of the homeassistant package to import the coordinator."""
    if "homeassistant" in sys.modules:
        return

    def module(name: str, **attrs) -> types.ModuleType:
        mod = types.ModuleType(name)
        mod.__dict__.update(attrs)
        sys.modules[name] = mod
        return mod

    class DataUpdateCoordinator:
        def __class_getitem__(cls, _):
            return cls

        def __init__(self, hass, **kwargs):
            self.hass = hass

    class UpdateFailed(Exception):
        pass

    class Store:
        saved: dict = {}

        def __class_getitem__(cls, _):
            return cls

        def __init__(self, hass, version, key):
            self.key = key

        async def async_load(self):
            return Store.saved.get(self.key)

        async def async_save(self, data):
            import copy

            Store.saved[self.key] = copy.deepcopy(data)

    module("aiohttp", ClientResponseError=type("ClientResponseError", (Exception,), {}), ClientSession=object)
    module("homeassistant")
    module("homeassistant.config_entries", ConfigEntry=object)
    module("homeassistant.core", HomeAssistant=object)
    module("homeassistant.exceptions", ConfigEntryAuthFailed=Exception, ConfigEntryError=Exception)
    module("homeassistant.helpers")
    module("homeassistant.helpers.storage", Store=Store)
    module(
        "homeassistant.helpers.update_coordinator",
        DataUpdateCoordinator=DataUpdateCoordinator,
        UpdateFailed=UpdateFailed,
    )
    module("homeassistant.helpers.aiohttp_client", async_get_clientsession=None)

    # Load the integration's modules without running its __init__ (which needs HA).
    pkg = types.ModuleType("mcas")
    pkg.__path__ = [str(ROOT / "custom_components" / "mcas")]
    sys.modules["mcas"] = pkg


if sys.version_info < (3, 10):  # let api.py's dataclass(slots=True) load on older Pythons
    import dataclasses

    _dataclass = dataclasses.dataclass

    def _dataclass_no_slots(*args, **kwargs):
        kwargs.pop("slots", None)
        return _dataclass(*args, **kwargs)

    dataclasses.dataclass = _dataclass_no_slots

_install_ha_stubs()
messages = importlib.import_module("mcas.messages")
coordinator_mod = importlib.import_module("mcas.coordinator")


MESSAGES_PAYLOAD = {
    "Table": [
        {
            "MessageID": 247,
            "Subject": "Absence Notification",
            "Sender": "Example School",
            "Date": "2026-09-18T12:37:22.833",
            "IsRead": True,
            "IsSchoolMessage": True,
            "Message": "Thank you for submitting an Absence Notification",
            "RecipientID": 1,
            "SenderID": 0,
        },
        {
            "MessageID": 250,
            "Subject": "Trip <b>reminder</b>",
            "Sender": "Example School",
            "Date": "2026-12-05T09:00:00",
            "IsRead": False,
            "IsSchoolMessage": True,
            "Message": "<p>Dear Parent,</p><p>Please bring a coat &amp; lunch.</p>",
        },
    ]
}

ANNOUNCEMENTS_PAYLOAD = {
    "Table": [
        {
            "AnnouncementID": 920,
            "AnnouncementType": "Announcement",
            "Date": "2026-12-04T15:19:50.197",
            "EventDate": "1900-01-01T00:00:00",
            "From": "Office",
            "IsRead": 1,
            "Message": "Dear Parent/Carer\n\nPlease do not park on the yellow lines.",
            "Title": "Parking/Driving",
        },
        {
            "AnnouncementID": 921,
            "AnnouncementType": "Announcement",
            "Date": "2026-12-06T10:00:00",
            "EventDate": "2026-12-18T00:00:00",
            "From": "Office",
            "IsRead": 0,
            "Message": "Christmas jumper day",
            "Title": "Jumper day",
        },
    ],
    "Table1": [
        {"AnnouncementID": 921, "FileName": "letter.pdf", "AttachmentsType": "pdf", "Data": "QUJD"},
    ],
}


class NormaliseTests(unittest.TestCase):
    def test_messages_newest_first_and_plain_text(self):
        result = messages.normalise_messages(MESSAGES_PAYLOAD)
        self.assertEqual([m["id"] for m in result], [250, 247])
        self.assertEqual(result[0]["text"], "Dear Parent,\nPlease bring a coat & lunch.")
        self.assertFalse(result[0]["read"])
        self.assertTrue(result[1]["read"])

    def test_announcements_read_flag_dates_and_attachments(self):
        result = messages.normalise_announcements(ANNOUNCEMENTS_PAYLOAD)
        self.assertEqual([a["id"] for a in result], [921, 920])
        self.assertFalse(result[0]["read"])  # IsRead is 0/1 here, not a bool
        self.assertTrue(result[1]["read"])
        self.assertEqual(result[0]["attachments"], ["letter.pdf"])
        self.assertIsNone(result[1]["event_date"])  # 1900-01-01 means "none"
        self.assertNotIn("Data", str(result))  # attachment contents dropped

    def test_bad_payloads(self):
        self.assertEqual(messages.normalise_messages(None), [])
        self.assertEqual(messages.normalise_messages({"Table": "x"}), [])
        self.assertEqual(messages.normalise_announcements({"Table": [{"Title": "no id"}]}), [])

    def test_new_items(self):
        items = messages.normalise_messages(MESSAGES_PAYLOAD)
        self.assertEqual(messages.new_items(items, None), ([], 250))  # first run: baseline
        fresh, high = messages.new_items(items, 247)
        self.assertEqual([i["id"] for i in fresh], [250])
        self.assertEqual(high, 250)
        self.assertEqual(messages.new_items([], 250), ([], 250))
        # A deleted newest message must not lower the mark (would re-fire later).
        self.assertEqual(messages.new_items(items[1:], 250), ([], 250))


class FakeClient:
    def __init__(self):
        self.messages = {"Table": [MESSAGES_PAYLOAD["Table"][0]]}
        self.announcements = {"Table": [ANNOUNCEMENTS_PAYLOAD["Table"][0]], "Table1": []}
        self.announcement_calls = []
        self.fail_messages = False
        self.per_child = None  # {student_id: {announcement ids}} or "fail"

    async def async_get_user_id(self):
        return "42"

    async def async_get_messages(self, user_id):
        if self.fail_messages:
            raise RuntimeError("boom")
        return self.messages

    async def async_get_announcements(self, user_id, student_ids):
        self.announcement_calls.append((user_id, student_ids))
        if self.per_child is not None and len(student_ids) == 1:
            wanted = self.per_child.get(student_ids[0], set())
            if wanted == "fail":
                raise RuntimeError("boom")
            return {
                "Table": [r for r in self.announcements["Table"] if r["AnnouncementID"] in wanted],
                "Table1": [],
            }
        return self.announcements


class FakeBus:
    def __init__(self):
        self.events = []

    def async_fire(self, event_type, data):
        self.events.append((event_type, data))


class CoordinatorInboxTests(unittest.TestCase):
    def setUp(self):
        sys.modules["homeassistant.helpers.storage"].Store.saved.clear()
        self.client = FakeClient()
        self.hass = types.SimpleNamespace(bus=FakeBus())
        self.entry = types.SimpleNamespace(entry_id="entry1", data={}, options={})
        self.children = [
            {"school_id": "9", "contact_id": "7", "student_id": "100", "school_name": "Example School", "name": "Alex Example"},
            {"school_id": "9", "contact_id": "7", "student_id": "101", "school_name": "Example School", "name": "Sam Example"},
        ]

    def make(self):
        return coordinator_mod.MCASDataUpdateCoordinator(
            self.hass, {("9", "7"): self.client}, self.entry
        )

    def run_inbox(self, coord):
        warnings: list[str] = []
        return asyncio.run(coord._async_update_inbox(self.children, warnings)), warnings

    def test_first_run_is_baseline_then_new_items_fire_once(self):
        coord = self.make()
        accounts, _ = self.run_inbox(coord)
        self.assertEqual(self.hass.bus.events, [])
        self.assertEqual(self.client.announcement_calls[0], ("42", ["100", "101"]))
        account = accounts["9:7"]
        self.assertEqual(account["school_name"], "Example School")
        self.assertEqual(len(account["messages"]), 1)

        self.client.messages = MESSAGES_PAYLOAD
        self.client.announcements = ANNOUNCEMENTS_PAYLOAD
        self.run_inbox(coord)
        fired = [(t, d["id"]) for t, d in self.hass.bus.events]
        self.assertEqual(fired, [("mcas_new_message", 250), ("mcas_new_announcement", 921)])
        self.assertEqual(self.hass.bus.events[0][1]["school_name"], "Example School")

        self.run_inbox(coord)  # nothing new: no repeats
        self.assertEqual(len(self.hass.bus.events), 2)

    def test_seen_ids_survive_restart(self):
        self.run_inbox(self.make())
        self.client.messages = MESSAGES_PAYLOAD
        restarted = self.make()  # new coordinator, same saved store
        self.run_inbox(restarted)
        self.assertEqual([d["id"] for _, d in self.hass.bus.events], [250])

    def test_failed_fetch_keeps_previous_data_and_does_not_fire(self):
        coord = self.make()
        self.run_inbox(coord)
        self.client.fail_messages = True
        accounts, warnings = self.run_inbox(coord)
        self.assertEqual(len(accounts["9:7"]["messages"]), 1)
        self.assertTrue(any("inbox messages" in w for w in warnings))
        self.assertEqual(self.hass.bus.events, [])

    def test_announcements_tagged_with_children(self):
        self.client.announcements = ANNOUNCEMENTS_PAYLOAD
        self.client.per_child = {"100": {920}, "101": {920, 921}}
        accounts, _ = self.run_inbox(self.make())
        tags = {a["id"]: a["children"] for a in accounts["9:7"]["announcements"]}
        self.assertEqual(tags, {920: ["Alex", "Sam"], 921: ["Sam"]})

    def test_failed_child_lookup_falls_back_to_everyone(self):
        self.client.announcements = ANNOUNCEMENTS_PAYLOAD
        self.client.per_child = {"100": "fail", "101": {921}}
        accounts, warnings = self.run_inbox(self.make())
        tags = {a["id"]: a["children"] for a in accounts["9:7"]["announcements"]}
        self.assertEqual(tags, {920: ["Alex", "Sam"], 921: ["Alex", "Sam"]})
        self.assertTrue(any("one child" in w for w in warnings))


if __name__ == "__main__":
    unittest.main()
