"""Python copy of the routing rules in examples/school_messages.yaml, for testing
them against an export (tools/export_inbox.py). Keep the patterns in step."""
from __future__ import annotations
import json, re, sys
IGNORE = r'\b(pfa|send|autis\w*|austis\w*|workshops?|family learning|parenting|questionnaire|survey|vacanc\w*|camps?|crafts|volunteers?|social media|piano|competition|open days?|starting school|coffee|thank you|house points?|forum|cricket|football|netball|drama|fundraising event|air ambulance|parkrun|reaching families|bags?2school|play cafe)\b'
ALWAYS = r'\b(safeguarding|closed|closure|snow|emergency|urgent)\b'
NOTIFY = r'\b(non[- ]uniform|jumper day|costumes?|nativity|christmas play|trips?|hot (school |christmas )?(lunch|meals?)|christmas lunch|deadline|tomorrow|parents? evening|pe|kits?|wellington|photo(graph)?s?|newsletters?|parking|driving|sweets|consent|road closure|flu|measurement|reading diar\w*|homework|curriculum|dates for your diary)\b'
DIGEST_ONLY: set[str] = set()  # set from the command line


def route(kind, title, children):
    if kind == "message": return "notify"
    if re.search(ALWAYS, title, re.I): return "notify"
    if re.search(IGNORE, title, re.I): return "ignore"
    if children and set(children) <= DIGEST_ONLY: return "digest"
    if re.search(NOTIFY, title, re.I): return "notify"
    return "digest"
if __name__ == "__main__":
    # Usage: python3 tools/route_rules.py local/inbox_export.json [DigestOnlyName ...]
    DIGEST_ONLY.update(sys.argv[2:])
    from collections import Counter

    data = json.load(open(sys.argv[1]))
    rows = [("message", m["subject"], []) for m in data["messages"]]
    rows += [("announcement", a["title"], a.get("children", [])) for a in data["announcements"]]
    print(Counter(route(*r) for r in rows))
    for kind, title, children in rows:
        print(f"{route(kind, title, children):7} {kind[:4]} {'/'.join(children):8} {title[:70]}")
