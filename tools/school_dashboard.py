"""Build the School dashboard config (Home Assistant Lovelace, storage mode).

    python3 tools/school_dashboard.py SENSOR_PREFIX [DigestOnlyName ...] > dashboard.json

SENSOR_PREFIX is the start of the inbox sensors' entity IDs, for example
sensor.my_school_messages (from "<school> messages" device). The page uses
the shared rules in custom_templates/school_route.jinja.
"""
from __future__ import annotations

import json
import sys

LIST_TEMPLATE = """{%- from 'school_route.jinja' import school_route -%}
{%- set items = state_attr('SENSOR', 'ATTR') or [] -%}
{%- set only = is_state('input_boolean.school_important_only', 'on') -%}
{%- set ns = namespace(shown=0) -%}
{%- for a in items -%}
{%- set kids = a.get('children') or [] -%}
{%- set route = school_route('KIND', a.get('TITLEKEY'), kids, DIGEST_ONLY) | trim -%}
{%- if not only or route == 'notify' -%}
{%- set ns.shown = ns.shown + 1 -%}
{%- set when = as_timestamp(a.date, 0) -%}
{%- set badge = {'notify': '🔔', 'digest': '🗞️', 'ignore': '💤'}[route] -%}
<details>
<summary>{{ badge }} <b>{{ a.get('TITLEKEY') or '(no subject)' }}</b>{{ ' <ha-icon icon="mdi:email-mark-as-unread"></ha-icon>' if not a.read }}<br>
<small>{{ when | timestamp_custom('%a %-d %b, %H:%M') if when else '' }}{{ ' · ' ~ (kids[0] if kids | count == 1 else 'All') if 'KIND' == 'announcement' }}{{ ' · from ' ~ a.sender if a.sender }}</small></summary>

{{ (a.get('text') or a.get('preview') or '') | replace('\\n', '  \\n') }}
{%- set files = a.get('files') or [] -%}
{%- for f in files if f.get('image') %}

<img src="{{ f.url }}" alt="{{ f.name }}" width="100%">
{%- endfor %}
{%- for f in files if not f.get('image') %}

📎 <a href="{{ f.url }}" target="_blank">{{ f.name }}</a>
{%- endfor %}
{%- set missing = (a.get('attachments') or []) | reject('in', files | map(attribute='name') | list) | list %}
{%- if missing %}

📎 {{ missing | join(', ') }} (open in MCAS)
{%- endif %}
{%- if a.get('event_date') %}

📅 Event date: {{ as_timestamp(a.event_date, 0) | timestamp_custom('%a %-d %b') }}
{%- endif %}
</details>

{% endif -%}
{%- endfor -%}
{%- if ns.shown == 0 -%}
Nothing to show{{ ' (important only is on)' if only }}.
{%- endif -%}"""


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
        "content": "🔔 notifies · 🗞️ evening digest · 💤 no alert. Tap an item to read it.",
    }
    toggle = {
        "type": "tile",
        "entity": "input_boolean.school_important_only",
        "name": "Important only",
        "tap_action": {"action": "toggle"},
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
                        {"type": "horizontal-stack", "cards": [
                            toggle,
                            {"type": "tile", "entity": f"{prefix}_unread_announcements", "name": "Unread"},
                        ]},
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
                        {"type": "tile", "entity": f"{prefix}_unread_messages", "name": "Unread"},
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
