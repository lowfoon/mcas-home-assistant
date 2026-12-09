"""Build the School dashboard config (Home Assistant Lovelace, storage mode).

    python3 tools/school_dashboard.py SENSOR_PREFIX [DigestOnlyName ...] > dashboard.json

SENSOR_PREFIX is the start of the inbox sensors' entity IDs, for example
sensor.my_school_messages (from "<school> messages" device). The page uses
the shared rules in custom_templates/school_route.jinja.
"""
from __future__ import annotations

import json
import pathlib
import sys

LIST_TEMPLATE = (pathlib.Path(__file__).resolve().parent / "school_dashboard_list.jinja").read_text()


def list_card(sensor: str, attr: str, kind: str, title_key: str, digest_only: list[str]) -> dict:
    content = (
        LIST_TEMPLATE.replace("SENSOR", sensor)
        .replace("ATTR", attr)
        .replace("KIND", kind)
        .replace("TITLEKEY", title_key)
        .replace("DIGEST_ONLY", json.dumps(digest_only))
    )
    return {"type": "markdown", "content": content}


def build(prefix: str, digest_only: list[str]) -> dict:
    legend = {
        "type": "markdown",
        "content": (
            '<sub><font color="#ffb300"><ha-icon icon="mdi:bell-ring-outline"></ha-icon></font> notifies · '
            '<font color="#64b5f6"><ha-icon icon="mdi:newspaper-variant-outline"></ha-icon></font> evening digest · '
            '<font color="grey"><ha-icon icon="mdi:bell-off-outline"></ha-icon></font> no alert, folded under Other · '
            '<font color="#ff8a65"><ha-icon icon="mdi:calendar"></ha-icon></font> event date</sub>'
        ),
    }
    return {
        "title": "School",
        "views": [
            {
                "title": "Announcements",
                "path": "announcements",
                "icon": "mdi:bullhorn",
                "type": "panel",
                "cards": [{
                    "type": "vertical-stack",
                    "cards": [
                        legend,
                        list_card(f"{prefix}_unread_announcements", "announcements", "announcement", "title", digest_only),
                    ],
                }],
            },
            {
                "title": "Messages",
                "path": "messages",
                "icon": "mdi:email",
                "type": "panel",
                "cards": [{
                    "type": "vertical-stack",
                    "cards": [
                        list_card(f"{prefix}_unread_messages", "messages", "message", "subject", digest_only),
                    ],
                }],
            },
        ],
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    print(json.dumps(build(sys.argv[1], sys.argv[2:]), indent=1, ensure_ascii=False))
