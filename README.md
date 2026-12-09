# MCAS for Home Assistant (messages fork)

> **Unofficial fork** of [ARCADIA Integrate MCAS](https://github.com/jeremypowell613-web/mcas-home-assistant) by Jeremy Powell. It adds school **inbox messages and announcements**. It is not the official ARCADIA project and is not endorsed by its author. See `NOTICE`.

Read-only Home Assistant custom integration for Bromcom MyChildAtSchool (MCAS).

## Messages and announcements (this fork)

Each MCAS parent account gets an extra device, **"<school> messages"**, with four sensors:

| Sensor | State | Attributes |
|---|---|---|
| Unread messages | number of unread inbox messages | latest 20 messages (subject, sender, date, preview, full text), `unread_ids` |
| Latest message | subject of the newest message | sender, date, read, full text |
| Unread announcements | number of unread announcements | latest 20 announcements (with full text and `children`), `unread_ids` |
| Latest announcement | title of the newest announcement | sender, date, event date, attachment names, full text |

It also fires an event for every new item, which is the easiest way to get a phone notification:

- `mcas_new_message`: `id`, `subject`, `sender`, `date`, `text`, `school_name`
- `mcas_new_announcement`: `id`, `title`, `sender`, `date`, `event_date`, `attachments`, `children` (first names of the children it was sent for), `text`, `school_name`

On first install the existing messages are treated as already seen, so you are not flooded with old ones. The last-seen IDs are saved, so restarts don't repeat or skip events. Everything is still read-only: the integration never marks messages as read, replies or deletes.

Example automation:

```yaml
automation:
  - alias: School message to phone
    triggers:
      - trigger: event
        event_type: mcas_new_message
      - trigger: event
        event_type: mcas_new_announcement
    actions:
      - action: notify.mobile_app_your_phone
        data:
          title: "{{ trigger.event.data.subject or trigger.event.data.title }}"
          message: "{{ trigger.event.data.text[:500] }}"
```

For a filter that notifies only for what matters, batches the rest into an 18:30 digest and ignores fundraising and support-service notices, see [`examples/school_messages.yaml`](examples/school_messages.yaml). Copy it into your Home Assistant `packages/` folder, set your phone's notify action and adjust the patterns. `tools/export_inbox.py` exports your own announcements and `tools/route_rules.py` shows how the patterns would sort them.

The rules themselves live in [`examples/custom_templates/school_route.jinja`](examples/custom_templates/school_route.jinja), and the calendar links in [`school_calendar.jinja`](examples/custom_templates/school_calendar.jinja) (copy both to your `custom_templates/` folder), so notifications and the dashboard agree. The evening digest adds up to four "📅" buttons (long-press the notification) that open a prefilled Google Calendar event for items with an upcoming date. `tools/school_dashboard.py` builds a **School** dashboard that lists the latest announcements and messages grouped by day: a routing icon coloured by alert type, the time on the right, the child as a coloured name, upcoming event dates highlighted with an "Add to Google Calendar" link, tap-to-expand text (greetings and sign-offs trimmed, the signer shown as sender), and no-alert items folded into a collapsed "Other" section; notification taps open it.

### Attachments

Attachments on the newest 20 announcements are downloaded once and kept in `<config>/.mcas_attachments/` (not the public `www` folder; older ones are removed). The announcement sensors list them under `files`, each with a short-lived signed link (valid 2 hours, refreshed every update) served by an authenticated Home Assistant view. PDFs and images open in the browser; other types download, sandboxed. The School dashboard shows images inline and links the rest.

Data is checked every 30 minutes, like the rest of the integration. Message text is excluded from the recorder (history database).

## Upstream release notes

Version 2.3 adds school-aware homework discovery. MCAS schools can expose homework through different official-client backends; the integration now checks the school's MCAS configuration, keeps the known extended-homework route, and safely falls back to the assignments and behaviour-homework backends when required.

It also includes:

- de-duplicated child discovery when MCAS returns the same student through multiple contact records;
- Home Assistant options/configure flow with child selection and registry cleanup;
- timetable, academic calendar, attendance, behaviour and homework entities;
- safe developer-ready diagnostics for unsupported or empty homework responses;
- a native Home Assistant update entity backed by GitHub releases.

## Install with HACS

The repository is HACS-compatible. Until it is accepted into the HACS default store, add it as a **Custom repository**:

1. Open HACS in Home Assistant.
2. Open the repository menu and choose **Custom repositories**.
3. Add `https://github.com/lowfoon/mcas-home-assistant`.
4. Choose the **Integration** category.
5. Install **MCAS for Home Assistant (messages fork)** and restart Home Assistant.
6. Open **Settings → Devices & services → Add integration** and search for **MCAS**.

## Manual install

Copy `custom_components/mcas` into your Home Assistant `/config/custom_components/mcas` directory and restart Home Assistant. Then open **Settings → Devices & services → Add integration** and search for **MCAS**.

Existing installations can replace only the integration files; the Home Assistant config entry does not need to be deleted.

## Updating

This fork does not load the upstream **Integration update** entity, because it would replace the fork with upstream releases and remove messages support. Update through HACS or by copying the files.

## Privacy and safety

The integration is read-only. It does not make payments, bookings, send messages, submit homework, or perform other MCAS mutations.

MCAS behaviour can differ by school. Homework parsing is intentionally defensive; if a school returns an unsupported structure, safe structural diagnostics are logged without passwords, bearer tokens, student names, student IDs or homework text.

No captured passwords, bearer tokens, student IDs, school IDs, contact IDs, or HAR files are committed to this repository.

## Issues

If something does not work, open an issue at:
https://github.com/lowfoon/mcas-home-assistant/issues

## Licence and attribution

Copyright © 2026 Jeremy Powell. The integration code is licensed under **GPL-3.0-or-later**. See `LICENSE` and `NOTICE`.

Modified and redistributed versions must follow the GPL requirements, including preserving applicable copyright/licence notices and identifying modifications where required. The ARCADIA name and logo are project branding; the software licence does not grant rights to present an unofficial fork as the official ARCADIA project.


## Payments (read-only)

For schools that enable MCAS Online Payments, ARCADIA exposes read-only Home Assistant sensors for outstanding payment items, outstanding balance and the next instalment due. Payment checkout, card changes and other write actions are deliberately not implemented.
