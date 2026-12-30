"""Watches ASU class search for section swaps that give Aarnav a freer week.

Instead of alerting on every seat that opens, this builds whole schedules out of the
sections that exist, throws away any with time conflicts, and alerts only when:

  1. FREE DAY   every section needed for a week with fewer campus days has a seat now
  2. FIRST STEP one swap toward a free day just opened, and one more section is still full
  3. LIGHTER    same campus days, but less time in class (for example an iCourse opened)

AFTER YOU SWAP SOMETHING: update CURRENT below, or the alerts will be about your old schedule.
"""
import datetime as dt
import itertools
import json
import os
import re
import sys
import time

import requests

TERM = "2271"  # Spring 2027
BASE = "https://eadvs-cscc-catalog-api.apps.asu.edu/catalog-microservices/api/v1/search/classes"
HEADERS = {"Authorization": "Bearer null", "User-Agent": "Mozilla/5.0"}
STATE_FILE = "state.json"

# Classes you're willing to move, and the class numbers you're in now.
# "main" is the lecture or lab, "rec" is the recitation (None if there isn't one).
# Left out on purpose, because they stay as they are: COM 222, PHY 131, DAT 300.
CURRENT = {
    "CSE 320": {"name": "Digital Hardware", "main": "10908", "rec": "15644"},
    "CSE 325": {"name": "Embedded Systems", "main": "14606", "rec": "34346"},
    "CSE 330": {"name": "Operating Systems", "main": "10904", "rec": "23638"},
    "MAT 343": {"name": "Linear Algebra", "main": "13482", "rec": None},
    "PHY 132": {"name": "Physics Lab", "main": "12912", "rec": None},
}

# These recitations are online now, so never trade one for an in-person recitation.
KEEP_REC_ONLINE = {"CSE 330"}

# Only these count. "ASU Online" is a separate program, so it's skipped.
LOCATIONS = {"TEMPE", "ICOURSE"}

LIGHTER_MINUTES = 45        # weekly class time a "lighter" option has to save
FIRST_STEP_MAX_SWAPS = 2    # only send "first step" alerts for plans this short

DAYS = ["M", "T", "W", "Th", "F", "S", "Su"]
SHORT = dict(zip(DAYS, ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]))
LONG = dict(zip(DAYS, ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                       "Saturday", "Sunday"]))


# ---------- reading ASU data ----------

def fetch(course):
    subject, number = course.split()
    params = {"refine": "Y", "campusOrOnlineSelection": "A", "catalogNbr": number,
              "subject": subject, "term": TERM, "honors": "F", "promod": "F",
              "searchType": "all"}
    for attempt in range(3):
        try:
            r = requests.get(BASE, params=params, headers=HEADERS, timeout=20)
            r.raise_for_status()
            classes = r.json()["classes"]
            if classes:
                return classes
            error = "no classes returned"
        except (requests.RequestException, ValueError, KeyError) as e:
            error = e
        print(f"{course}: attempt {attempt + 1} failed: {error}")
        time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"Could not load {course}")


def minutes(text):
    t = dt.datetime.strptime(text.strip(), "%I:%M %p")
    return t.hour * 60 + t.minute


def parse(course, record):
    """Turn one ASU record into the few things we need, or None if it can't be used."""
    c = record["CLAS"]
    if c.get("LOCATION") not in LOCATIONS or c.get("CLASSSTAT", "A") != "A":
        return None

    meetings = []  # (day, start, end)
    starts, ends = c.get("STARTTIMES") or [], c.get("ENDTIMES") or []
    for days, start, end in zip(record.get("DAYLIST") or [], starts, ends):
        for day in re.findall(r"Th|Su|M|T|W|F|S", days.replace("&nbsp;", "")):
            if not (start and end):
                return None
            meetings.append((day, minutes(start), minutes(end)))
    if not meetings and c.get("INSTRUCTIONMODE") == "P":
        return None  # in person, but the time isn't posted yet

    # seatInfo is the live count. CLAS.ENRLTOT is only refreshed about once a day.
    live = record["seatInfo"]
    teachers = [t for t in c.get("INSTRUCTORSLIST") or [] if t and t != "Staff"]
    return {
        "nbr": str(c["CLASSNBR"]),
        "course": course,
        "part": "rec" if float(c.get("UNITSMAXIMUM") or 0) == 0 else "main",
        "group": c.get("ASSOCIATEDCLASS"),  # ties a recitation to its lecture
        "meetings": meetings,
        "seats": max(0, int(live["ENRL_CAP"]) - int(live["ENRL_TOT"])),
        "reserved": c.get("HASACTIVERESERVEDSEATS") == "Y",
        "teacher": ", ".join(teachers),
        "icourse": c["LOCATION"] == "ICOURSE",
        "half": {"A": "first half of the semester only",
                 "B": "second half of the semester only"}.get(c.get("SESSIONCODE"), ""),
        "deadline": (c.get("ENROLLDEADLINE") or "")[:10],
    }


# ---------- working out schedules ----------

def clash(a, b):
    return any(d1 == d2 and s1 < e2 and s2 < e1
               for d1, s1, e1 in a["meetings"] for d2, s2, e2 in b["meetings"])


def fits(sections):
    return not any(clash(a, b) for a, b in itertools.combinations(sections, 2))


def campus_days(sections):
    return {m[0] for s in sections for m in s["meetings"]}


def class_minutes(sections):
    return sum(end - start for s in sections for _, start, end in s["meetings"])


def choices(course, sections, today):
    """Every way to take one course: (lecture,) or (lecture, matching recitation)."""
    cur = CURRENT[course]
    mine = {cur["main"], cur["rec"]}
    usable = [s for s in sections
              if s["nbr"] in mine or not s["deadline"] or s["deadline"] >= today]
    mains = [s for s in usable if s["part"] == "main"]
    recs = [s for s in usable if s["part"] == "rec"]
    if course in KEEP_REC_ONLINE:
        recs = [r for r in recs if not r["meetings"]]
    out = []
    for m in mains:
        linked = [r for r in recs if r["group"] == m["group"]]
        if linked:
            out += [(m, r) for r in linked]
        elif cur["rec"] is None:
            out.append((m,))
    return out


def make_plans(data, today):
    """All conflict-free schedules that beat the current one, without needless swaps."""
    mine = {n for c in CURRENT.values() for n in (c["main"], c["rec"]) if n}
    now = [s for secs in data.values() for s in secs if s["nbr"] in mine]
    missing = mine - {s["nbr"] for s in now}
    if missing:
        raise RuntimeError(f"Your current sections are missing from class search: {missing}")
    if not fits(now):
        raise RuntimeError("CURRENT has a time conflict in it, so check the class numbers")
    now_days, now_minutes = campus_days(now), class_minutes(now)

    schedules = [()]
    for course, secs in data.items():
        schedules = [s + o for s in schedules for o in choices(course, secs, today)
                     if not any(clash(a, b) for a in s for b in o) and fits(o)]

    plans = []
    for sched in schedules:
        days, mins = campus_days(sched), class_minutes(sched)
        if len(days) < len(now_days):
            kind = "free"
        elif len(days) == len(now_days) and mins <= now_minutes - LIGHTER_MINUTES:
            kind = "lighter"
        else:
            continue
        changes = [s for s in sched if s["nbr"] not in mine]
        plans.append({"kind": kind, "sched": sched, "changes": changes,
                      "ids": frozenset(s["nbr"] for s in changes),
                      "swaps": len({s["course"] for s in changes}),
                      "days": len(days), "freed": sorted(now_days - days, key=DAYS.index),
                      "saved": now_minutes - mins,
                      "full": [s for s in changes if s["seats"] == 0]})

    # Best first: fewest campus days, fewest swaps, no reserved seats, least class time.
    plans.sort(key=lambda p: (p["days"], p["swaps"], len(p["changes"]),
                              any(s["reserved"] for s in p["changes"]), -p["saved"],
                              sorted(p["ids"])))
    # Drop a plan if some of its swaps alone would do just as well.
    kept = []
    for p in plans:
        if not any(q["ids"] < p["ids"] and q["days"] <= p["days"]
                   and q["saved"] >= p["saved"] for q in plans):
            kept.append(p)
    return now, kept


def ordered_steps(now, plan):
    """Order the swaps so each one fits with whatever you still have at that point."""
    held, todo, steps = list(now), {}, []
    for s in plan["changes"]:
        todo.setdefault(s["course"], []).append(s)
    clean = True
    while todo:
        for course, new in todo.items():
            parts = {s["part"] for s in new}
            rest = [h for h in held if not (h["course"] == course and h["part"] in parts)]
            if fits(rest + new):
                break
        else:
            clean = False  # no order avoids an overlap, so take the next one anyway
            course = next(iter(todo))
            new = todo[course]
            parts = {s["part"] for s in new}
            rest = [h for h in held if not (h["course"] == course and h["part"] in parts)]
        held = rest + new
        steps.append(new)
        del todo[course]
    return steps, clean


# ---------- wording ----------

def clock(m):
    return f"{(m // 60 - 1) % 12 + 1}:{m % 60:02d} {'AM' if m < 720 else 'PM'}"


def join(words):
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def when(s):
    if not s["meetings"]:
        text = "iCourse, no set time" if s["icourse"] else "online, no set time"
    else:
        times = {}
        for d, start, end in s["meetings"]:
            times.setdefault((start, end), []).append(d)
        text = ", ".join(f"{'/'.join(SHORT[d] for d in sorted(ds, key=DAYS.index))} "
                         f"{clock(a)} to {clock(b)}" for (a, b), ds in times.items())
    return f"{text} ({s['half']})" if s["half"] else text


def label(s):
    name = f"{CURRENT[s['course']]['name']} ({s['course']})"
    return name + " recitation" if s["part"] == "rec" else name


def seats(s):
    if s["seats"] == 0:
        return "FULL"
    return f"{s['seats']} seat{'' if s['seats'] == 1 else 's'} open"


def section_line(s):
    bits = [f"class {s['nbr']}", when(s)]
    if s["teacher"]:
        bits.append(s["teacher"])
    bits.append(seats(s))
    return ", ".join(bits)


def step_text(new):
    return "\n   ".join(f"{label(s)}: switch to {section_line(s)}" for s in new)


def week_text(sched):
    lines = []
    for d in DAYS[:5] + [d for d in DAYS[5:] if d in campus_days(sched)]:
        today = [(a, b) for s in sched for day, a, b in s["meetings"] if day == d]
        if today:
            lines.append(f"{SHORT[d]}: {clock(min(a for a, _ in today))} to "
                         f"{clock(max(b for _, b in today))}")
        else:
            lines.append(f"{SHORT[d]}: OFF")
    return "\n".join(lines)


def reserved_note(sections):
    held = [s["nbr"] for s in sections if s["reserved"]]
    if not held:
        return ""
    return (f"\n\nHeads up: class {join(held)} holds some seats for certain students, "
            "so My ASU may not let you in.")


def backups(best, ready):
    """Other open sections that can stand in for one section of the best plan."""
    out = []
    for p in ready:
        extra, gone = p["ids"] - best["ids"], best["ids"] - p["ids"]
        if p["days"] == best["days"] and len(extra) == len(gone) == 1:
            s = next(x for x in p["changes"] if x["nbr"] in extra)
            out.append(f"{label(s)}: {section_line(s)}")
    return out[:2]


def ready_message(now, best, ready):
    steps, clean = ordered_steps(now, best)
    n = len(steps)
    count = "1 swap" if n == 1 else f"{n} swaps"
    if best["kind"] == "free":
        if best["freed"]:
            day = join(LONG[d] + "s" for d in best["freed"])
            title = f"You can get {day} off right now"
        else:
            title = "You can get an extra day off right now"
    else:
        title = "A lighter week is open"
    if best["kind"] == "free":
        intro = f"It takes {count}, and everything you need has a seat."
    else:
        hours = f"{best['saved'] / 60:.1f}".rstrip("0").rstrip(".")
        unit = "hour" if hours == "1" else "hours"
        intro = (f"It takes {count} and cuts about {hours} {unit} of in-person class a week. "
                 "You'd be on campus the same number of days.")
    body = intro + "\n\n"
    body += "\n".join(f"{i}. {step_text(s)}" for i, s in enumerate(steps, 1))
    body += "\n\nUse Swap in My ASU. Don't drop anything first."
    if n > 1:
        body += (" Go in this order so nothing overlaps." if clean else
                 " Some of these overlap until all are done, so check with your advisor "
                 "before you start.")
    body += reserved_note(best["changes"])
    body += "\n\nYour new week:\n" + week_text(best["sched"])
    spare = backups(best, ready)
    if spare:
        body += "\n\nBackup if one fills up:\n" + "\n".join(spare)
    return title, body


def first_step_message(now, plan, new):
    day = join(LONG[d] + "s" for d in plan["freed"]) if plan["freed"] else "an extra day"
    title = f"Step 1 of 2 toward {day} off is open"
    waiting = plan["full"][0]
    swaps = join(f"{CURRENT[s['course']][s['part']]} to {s['nbr']}" for s in new)
    body = (f"Do this now: {step_text(new)}\n\n"
            "Use Swap in My ASU. Don't drop anything first. It fits with your "
            "current classes.\n\n"
            f"Still waiting on: {label(waiting)}, class {waiting['nbr']}, {when(waiting)}. "
            f"It's full, so you won't have {day} off yet. I'll tell you when it opens."
            f"\n\nAfter you swap, change {swaps} at the top of check.py. "
            "Otherwise I'll still be checking against your old schedule.")
    return title, body + reserved_note(new)


# ---------- deciding what to send ----------

def first_steps(now, plans):
    """Swaps you can make today where exactly one other section is still full."""
    found = {}
    for p in plans:
        if p["kind"] != "free" or p["swaps"] != FIRST_STEP_MAX_SWAPS or len(p["full"]) != 1:
            continue
        steps, clean = ordered_steps(now, p)
        if clean and all(s["seats"] for s in steps[0]):
            found.setdefault("+".join(sorted(s["nbr"] for s in steps[0])), (p, steps[0]))
    return found


def decide(now, plans, state):
    """Returns (alerts to send, new state). Each alert is (title, body, priority, tag)."""
    ready = [p for p in plans if not p["full"]]
    keys = {"+".join(sorted(p["ids"])): p for p in ready}
    before = state.get("ready", {})  # plan -> campus days, as of the last run
    alerts, steps = [], {}

    if ready:
        best = ready[0]
        still_open = [d for k, d in before.items() if k in keys]
        # Alert if nothing you already know about still works, or this one is better.
        rank = [best["days"], 0 if best["kind"] == "free" else 1]
        if not still_open or rank < min(still_open):
            title, body = ready_message(now, best, ready)
            free = best["kind"] == "free"
            alerts.append((title, body, "urgent" if free else "default",
                           "tada" if free else "bulb"))
    if not any(p["kind"] == "free" for p in ready):
        steps = first_steps(now, plans)
        if steps and not set(steps) & set(state.get("first_steps", [])):
            plan, new = next(iter(steps.values()))
            title, body = first_step_message(now, plan, new)
            alerts.append((title, body, "high", "hourglass_flowing_sand"))

    new_state = {"ready": {k: [p["days"], 0 if p["kind"] == "free" else 1]
                           for k, p in keys.items()},
                 "first_steps": sorted(steps)}
    return alerts, new_state


def notify(title, body, priority, tag):
    print(f"ALERT [{priority}] {title}\n{body}\n")
    r = requests.post(f"https://ntfy.sh/{os.environ['NTFY_TOPIC']}",
                      data=body.encode("utf-8"),
                      headers={"Title": title, "Priority": priority, "Tags": tag,
                               "Click": "https://my.asu.edu"}, timeout=15)
    r.raise_for_status()


def main():
    try:
        with open(STATE_FILE) as f:
            state = json.load(f)
    except FileNotFoundError:
        state = {}

    today = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=7)).date().isoformat()
    data = {}
    try:
        for course in CURRENT:
            data[course] = [s for s in (parse(course, r) for r in fetch(course)) if s]
        now, plans = make_plans(data, today)
    except RuntimeError as e:
        sys.exit(f"Stopped without changing anything: {e}")

    print(f"{len(plans)} better schedules exist, "
          f"{sum(not p['full'] for p in plans)} with every seat open.")
    for p in plans[:5]:
        print(f"  {p['kind']}, {p['days']} campus days:",
              "; ".join(f"{s['course']} {s['nbr']} ({seats(s)})" for s in p["changes"]))

    alerts, new_state = decide(now, plans, state)
    for alert in alerts:
        notify(*alert)
    with open(STATE_FILE, "w") as f:
        json.dump(new_state, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
