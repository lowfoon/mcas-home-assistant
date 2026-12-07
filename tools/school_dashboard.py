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
{%- set icons = {'notify': 'mdi:bell-ring-outline', 'digest': 'mdi:newspaper-variant-outline', 'ignore': 'mdi:bell-off-outline'} -%}
{%- set today = now().strftime('%Y-%m-%d') -%}
{%- set yesterday = (now() - timedelta(days=1)).strftime('%Y-%m-%d') -%}
{%- set week_ago = as_timestamp(today_at()) - 6 * 86400 -%}
{%- macro day_name(when) -%}
{%- set day = when | timestamp_custom('%Y-%m-%d') if when else '' -%}
{{ 'Today' if day == today else 'Yesterday' if day == yesterday
  else when | timestamp_custom('%A') if when >= week_ago
  else when | timestamp_custom('%a %-d %B' ~ ('' if day[:4] == today[:4] else ' %Y')) if when
  else 'Undated' }}
{%- endmacro -%}
{%- macro item(a, route, show_day) -%}
{%- set kids = a.get('children') or [] -%}
{%- set when = as_timestamp(a.date, 0) -%}
{%- set quiet = route == 'ignore' -%}
{%- set title = a.get('TITLEKEY') or '(no subject)' -%}
{%- set body = (a.get('text') or a.get('preview') or '') | trim -%}
{%- set body = body | regex_replace('^(Dear|Good (morning|afternoon|evening)|Hello|Hi)[ ,!][^\\n]*\\n+', '', ignorecase=True) -%}
{%- set sign = body | regex_findall('\\n+(?:Kind|Best|Warm|Many)? ?regards,?[ \\t]*\\n+((?:[^\\n]+\\n?){1,2})$', ignorecase=True) -%}
{%- if sign -%}
{%- set body = body | regex_replace('\\n+(?:Kind|Best|Warm|Many)? ?regards,?[ \\t]*\\n+(?:[^\\n]+\\n?){1,2}$', '', ignorecase=True) -%}
{%- endif -%}
{%- set by = (sign[0] | trim | replace('\\n', ', ')) if sign else a.sender -%}
{%- set meta = [(day_name(when) ~ ' ' if show_day else '') ~ (when | timestamp_custom('%H:%M') | replace('00:00', '') if when else '')]
  + ([kids[0]] if 'KIND' == 'announcement' and kids | count == 1 else []) -%}
<details>
<summary>{{ '<font color="grey">' if quiet }}<ha-icon icon="{{ icons[route] }}"></ha-icon> {{ title if quiet else '<b>' ~ title ~ '</b>' }}{{ '</font>' if quiet }} <font color="grey"><sub>{{ meta | reject('eq', '') | join(' · ') }}</sub></font></summary>

{{ body | replace('\\n', '  \\n') }}
{%- set files = a.get('files') or [] -%}
{%- for f in files if f.get('image') %}

<img src="{{ f.url }}" alt="{{ f.name }}" width="100%">
{%- endfor %}
{%- for f in files if not f.get('image') %}

<ha-icon icon="mdi:paperclip"></ha-icon> <a href="{{ f.url }}" target="_blank">{{ f.name }}</a>
{%- endfor %}
{%- set missing = (a.get('attachments') or []) | reject('in', files | map(attribute='name') | list) | list %}
{%- if missing %}

<ha-icon icon="mdi:paperclip"></ha-icon> {{ missing | join(', ') }} (open in MCAS)
{%- endif %}
{%- if a.get('event_date') %}

<ha-icon icon="mdi:calendar"></ha-icon> {{ as_timestamp(a.event_date, 0) | timestamp_custom('%A %-d %B') }}
{%- endif %}
{%- if by %}

<font color="grey"><sub>From {{ by }}</sub></font>
{%- endif %}
<hr>
</details>
{%- endmacro -%}
{%- set ns = namespace(day='', main=0, other=[]) -%}
{%- for a in items -%}
{%- set route = school_route('KIND', a.get('TITLEKEY'), a.get('children') or [], DIGEST_ONLY) | trim -%}
{%- if route == 'ignore' -%}
{%- set ns.other = ns.other + [a] -%}
{%- else -%}
{%- set ns.main = ns.main + 1 -%}
{%- set when = as_timestamp(a.date, 0) -%}
{%- set day = when | timestamp_custom('%Y-%m-%d') if when else '' -%}
{%- if day != ns.day -%}
{%- set ns.day = day %}
<h4>{{ day_name(when) }}</h4>

{% endif -%}
{{ item(a, route, false) }}

{% endif -%}
{%- endfor -%}
{%- if ns.main == 0 -%}
Nothing important right now.
{%- endif -%}
{%- if ns.other %}

<details>
<summary><font color="grey"><ha-icon icon="mdi:bell-off-outline"></ha-icon> Other announcements ({{ ns.other | count }})</font></summary>

{% for a in ns.other -%}
{{ item(a, 'ignore', true) }}

{% endfor -%}
</details>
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
        "content": (
            '<font color="grey"><sub><ha-icon icon="mdi:bell-ring-outline"></ha-icon> notifies · '
            '<ha-icon icon="mdi:newspaper-variant-outline"></ha-icon> evening digest · '
            '<ha-icon icon="mdi:bell-off-outline"></ha-icon> no alert, folded under Other</sub></font>'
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
