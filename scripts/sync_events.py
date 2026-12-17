#!/usr/bin/env python3
"""Update the meet-up city cards in index.html from the Luma calendar's iCal feed.

This script keeps the city cards honest: when a city's next event is on Luma, its card flips to
"Registration open" with the real date and a Register button; when no upcoming event
exists, it falls back to a compact resting card ("Date coming soon" or "Venue TBD",
with no date block or button; the note above the grid covers the dates).

Only two blocks inside a card are touched: the status pill and everything from
<div class="when"> onward. The venue paragraph, the city name, and the card's position
are left exactly as a human wrote them.

Usage
  python3 scripts/sync_events.py            # rewrite index.html in place
  python3 scripts/sync_events.py --check    # exit 1 if the file is out of date (no writes)
  python3 scripts/sync_events.py --ics FILE # read a local .ics instead of fetching

Environment
  ACA_ICS_URL   override the calendar feed URL
"""
import argparse, os, re, sys, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Luma calendar iCal feed. Confirm from the calendar page's Subscribe / Add to Calendar link.
# `or` rather than a get() default: CI passes an empty string when the repository variable
# is unset, and an empty string must fall back too.
DEFAULT_ICS = "https://api.lu.ma/ics/get?entity=calendar&id=cal-PWZSiCpJoPE914l"
ICS_URL = (os.environ.get("ACA_ICS_URL") or "").strip() or DEFAULT_ICS
CALENDAR = "https://luma.com/aicyberalliance?utm_source=website"
PAGE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index.html")

# Which words in an event's title or location mean "this is that city's meet-up".
# Order matters: the first city whose tokens match wins, so put the more specific first.
CITY_TOKENS = {
    "Austin":         ["austin"],
    "Washington DC":  ["washington dc", "tysons", " dc:", " dc ", "vienna, va"],
    "SF Bay Area":    ["bay area", "sf bay", "snowflake", "san jose", "santa clara", "menlo park"],
    "San Francisco":  ["san francisco"],
    "Boston":         ["boston", "cambridge, ma"],
}

# Luma's feed stamps every event in UTC with no TZID, so the feed alone cannot say what
# time a city sees. Without this an evening meet-up renders in UTC and rolls onto the
# next calendar day: Austin's 6pm CST start showed up as "Wed, Nov 11 · 12 AM UTC".
CITY_TZ = {
    "Austin":         "America/Chicago",
    "Washington DC":  "America/New_York",
    "SF Bay Area":    "America/Los_Angeles",
    "San Francisco":  "America/Los_Angeles",
    "Boston":         "America/New_York",
}


def fetch(path=None):
    if path:
        return open(path, encoding="utf-8").read()
    if not ICS_URL.startswith(("http://", "https://")):
        raise SystemExit("Feed URL looks wrong: %r. Set the ACA_ICS_URL repository variable "
                         "to the calendar's Subscribe link." % ICS_URL)
    print("Feed: %s" % ICS_URL)
    req = urllib.request.Request(ICS_URL, headers={"User-Agent": "ai-cyber-alliance-site"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        raise SystemExit("Could not read the calendar feed (%s). Nothing was changed. If the "
                         "address is wrong, set the ACA_ICS_URL repository variable from the "
                         "calendar's Subscribe link." % e)


def parse_ics(text):
    """Minimal VEVENT reader: enough for Luma's feed, no dependencies."""
    text = re.sub(r"\r?\n[ \t]", "", text)          # unfold continuation lines
    events = []
    for block in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", text, re.S):
        ev = {}
        for line in block.strip().splitlines():
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            name = key.split(";")[0].upper()
            params = dict(
                p.split("=", 1) for p in key.split(";")[1:] if "=" in p
            )
            if name in ("DTSTART", "DTEND"):
                ev[name] = (value.strip(), params.get("TZID"))
            else:
                ev[name] = value.strip().replace("\\,", ",").replace("\\n", " ")
        if "DTSTART" in ev:
            events.append(ev)
    return events


def to_dt(raw):
    value, tzid = raw
    if value.endswith("Z"):
        return datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=ZoneInfo("UTC"))
    if "T" in value:
        dt = datetime.strptime(value, "%Y%m%dT%H%M%S")
        return dt.replace(tzinfo=ZoneInfo(tzid)) if tzid else dt.replace(tzinfo=ZoneInfo("UTC"))
    return datetime.strptime(value, "%Y%m%d").replace(tzinfo=ZoneInfo(tzid or "UTC"))


# The calendar also features other groups' events (e.g. "Cyber Drinks Austin, with Stripe").
# Only titles carrying one of these series names can fill a city card; the rest are
# listed in the run log as skipped.
MEETUP_TITLES = ["ai cyber alliance", "ai security night"]


def is_meetup(ev):
    title = ev.get("SUMMARY", "").lower()
    return any(t in title for t in MEETUP_TITLES)


def match_city(ev):
    hay = (ev.get("SUMMARY", "") + " " + ev.get("LOCATION", "")).lower()
    for city, tokens in CITY_TOKENS.items():
        if any(t in hay for t in tokens):
            return city
    return None


def next_events(events, now):
    """Earliest upcoming meet-up per city, upcoming meet-ups no city claimed, and
    upcoming events that aren't ours (featured on the calendar, never shown on a card)."""
    best, unmatched, featured = {}, [], []
    for ev in events:
        start = to_dt(ev["DTSTART"])
        if start < now:
            continue
        if not is_meetup(ev):
            featured.append(ev)
            continue
        city = match_city(ev)
        if not city:
            unmatched.append(ev)
            continue
        if city not in best or start < to_dt(best[city]["DTSTART"]):
            best[city] = ev
    return best, unmatched, featured


# The trailing line inside <div class="when">. Cards that aren't a standard two-or-three
# talks evening override it here; anything absent gets DEFAULT_BLURB.
DEFAULT_BLURB = "Two to three talks, Q&amp;A, networking"
CITY_BLURB = {
}


def city_zone(ev, city):
    tzid = ev["DTSTART"][1] or CITY_TZ.get(city)
    return ZoneInfo(tzid) if tzid else ZoneInfo("UTC")


def local_start(ev, city):
    """Event start in the city's own time zone (the feed is UTC; see CITY_TZ)."""
    return to_dt(ev["DTSTART"]).astimezone(city_zone(ev, city))


def event_end(ev):
    start = to_dt(ev["DTSTART"])
    return to_dt(ev["DTEND"]) if "DTEND" in ev else start + timedelta(hours=2)


def when_line(ev, city=None):
    start, end = to_dt(ev["DTSTART"]), event_end(ev)
    local = city_zone(ev, city)
    start, end = start.astimezone(local), end.astimezone(local)

    def clock(d):
        h = d.strftime("%I").lstrip("0") or "12"
        return h + (":%s" % d.strftime("%M") if d.minute else "") + d.strftime(" %p")

    date = "%s, %s %d, %d" % (start.strftime("%a"), start.strftime("%b"), start.day, start.year)
    # "6–8 PM" reads better than "6 PM–8 PM", but only drop the opening meridiem when both
    # ends share it: an 11 PM–1 AM range collapsed to "11–1 AM" says the wrong thing.
    first = clock(start)
    if start.strftime("%p") == end.strftime("%p"):
        first = first.rsplit(" ", 1)[0]
    times = "%s–%s %s" % (first, clock(end), start.strftime("%Z"))
    blurb = CITY_BLURB.get(city, DEFAULT_BLURB)
    return "<strong>%s</strong> · %s<br>%s" % (date, times, blurb)


def event_url(ev):
    for key in ("URL", "X-ALT-DESC", "DESCRIPTION"):
        m = re.search(r"https?://(?:lu\.ma|luma\.com)/[A-Za-z0-9\-_]+", ev.get(key, ""))
        if m:
            return m.group(0).replace("lu.ma", "luma.com")
    return CALENDAR


def event_id(ev):
    m = re.search(r"evt-[A-Za-z0-9]+", ev.get("UID", "") + " " + ev.get("URL", ""))
    return m.group(0) if m else None


def render(city, ev, venue_tbd=False):
    """Return (opening_tag, status_span, tail) for a card.

    With no upcoming event the card falls back to its compact resting state: status,
    name and venue, and an empty tail (no date block, no button; the note above the
    grid covers every resting city). The status depends on whether a venue is secured:
    "Venue TBD" for cities still looking for space, "Date coming soon" for cities that
    have a host. index.html's ended-event script produces the same markup.
    """
    if not ev:
        resting = ('<span class="status"><span class="dot"></span>Venue TBD</span>'
                   if venue_tbd else
                   '<span class="status soon"><span class="dot"></span>Date coming soon</span>')
        return ('<div class="city" data-city="%s">' % city, resting, "")
    url, eid = event_url(ev), event_id(ev)
    # data-ends lets the page retire the card by itself once the event is over (see index.html).
    ends = event_end(ev).astimezone(city_zone(ev, city)).isoformat(timespec="seconds")
    attrs = ' data-luma-action="checkout" data-luma-event-id="%s" data-luma-utm-source="website"' % eid if eid else ""
    return (
        '<div class="city live" data-city="%s" data-ends="%s">' % (city, ends),
        '<span class="status open"><span class="dot"></span>Registration open</span>',
        '<div class="when">%s</div>\n'
        '        <div class="acts">\n'
        '          <a class="btn btn-primary btn-sm" href="%s" target="_blank" rel="noopener"%s>Register →</a>\n'
        '          <a class="more" href="%s" target="_blank" rel="noopener">Event details ↗</a>\n'
        '        </div>' % (when_line(ev, city), url, attrs, url),
    )


CARD = re.compile(
    r'(<div class="city[^"]*" data-city="(?P<city>[^"]+)"[^>]*>)\s*\n'
    r'\s*(?P<status><span class="status[^>]*>.*?</span>)\s*\n'
    r'(?P<middle>.*?)'
    r'(?P<tail><div class="when">.*?</div>\s*\n\s*<div class="acts">.*?</div>)?\s*\n\s*</div>',
    re.S,
)


WHEN_BLURB = re.compile(r'(<div class="when">.*?<br>)(.*?)(</div>)', re.S)
REGISTER_HREF = re.compile(r'<a class="btn btn-primary[^"]*" href="([^"]+)"')


def keep_blurb(old_tail, new_tail):
    """Keep a hand-written description when the card still points at the same event.

    The generated tail always carries DEFAULT_BLURB (or CITY_BLURB). Without this, every
    run overwrote descriptions like "Speakers to be announced" with the generic line.
    A new event, or a card falling back to its resting state, still gets the fresh text.
    """
    if not old_tail or not new_tail:
        return new_tail
    old_href, new_href = REGISTER_HREF.search(old_tail), REGISTER_HREF.search(new_tail)
    old_blurb = WHEN_BLURB.search(old_tail)
    if not (old_href and new_href and old_blurb) or old_href.group(1) != new_href.group(1):
        return new_tail
    return WHEN_BLURB.sub(lambda m: m.group(1) + old_blurb.group(2) + m.group(3), new_tail, count=1)


def apply(html, upcoming):
    """Rewrite the cards. Returns (html, cities changed, cities that have a card)."""
    changed, seen = [], []

    def sub(m):
        city = m.group("city")
        seen.append(city)
        middle = m.group("middle").rstrip()
        opening, status, tail = render(city, upcoming.get(city), venue_tbd='class="tbd"' in middle)
        tail = keep_blurb(m.group("tail"), tail)
        if tail:
            new = "%s\n        %s\n%s\n        %s\n      </div>" % (opening, status, middle, tail)
        else:
            new = "%s\n        %s\n%s\n      </div>" % (opening, status, middle)
        if new != m.group(0):
            changed.append(city)
        return new

    return CARD.sub(sub, html), changed, seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ics")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    events = parse_ics(fetch(args.ics))
    if not events:
        print("No events found in the feed; leaving index.html alone.", file=sys.stderr)
        return 0
    upcoming, unmatched, featured = next_events(events, datetime.now(ZoneInfo("UTC")))
    html = open(PAGE, encoding="utf-8").read()
    new, changed, seen = apply(html, upcoming)

    listed = ", ".join("%s → %s" % (c, local_start(e, c).strftime("%b %d")) for c, e in sorted(upcoming.items()))
    print("Upcoming on Luma: %s" % (listed or "none"))
    # Events the cards can't show. They are still on the Luma calendar, but nobody would
    # otherwise notice that a city's card never flips to "Registration open".
    for ev in featured:
        print("Skipped (not an AI Cyber Alliance meet-up title): %r, %s"
              % (ev.get("SUMMARY", "untitled"), to_dt(ev["DTSTART"]).strftime("%b %d")))
    for ev in unmatched:
        print("WARNING: no city matches %r (%s, %s). Add its words to CITY_TOKENS and CITY_TZ."
              % (ev.get("SUMMARY", "untitled"), ev.get("LOCATION", "no location"),
                 to_dt(ev["DTSTART"]).strftime("%b %d")))
    for city in sorted(set(upcoming) - set(seen)):
        print("WARNING: %s has an upcoming event but no card in index.html. Add one from the city templates." % city)
    if not changed:
        print("Cards already match the calendar.")
        return 0
    if args.check:
        print("Out of date: %s" % ", ".join(changed), file=sys.stderr)
        return 1
    open(PAGE, "w", encoding="utf-8").write(new)
    print("Updated: %s" % ", ".join(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
