"""Offline tests using Spring 2027 sections as listed on 2026-12-29. Run: python test_check.py"""
import copy

import check

# number, units, linked group, location, mode, days, start, end, cap, enrolled, teacher, reserved
SECTIONS = {
    "CSE 320": [
        ("10908", 3, "1001", "TEMPE", "P", "T Th", "1:30 PM", "2:45 PM", 60, 45, "Sarma Vrudhula", "N"),
        ("15644", 0, "1001", "TEMPE", "P", "T", "10:30 AM", "11:10 AM", 60, 45, "Sarma Vrudhula", "N")],
    "CSE 325": [
        ("14606", 3, "1001", "TEMPE", "P", "M W", "10:30 AM", "11:45 AM", 125, 108, "Soumya Indela", "N"),
        ("14960", 0, "1001", "TEMPE", "P", "M", "3:00 PM", "3:50 PM", 25, 24, "Soumya Indela", "N"),
        ("14961", 0, "1001", "TEMPE", "P", "W", "3:00 PM", "3:50 PM", 25, 25, "Soumya Indela", "N"),
        ("27396", 0, "1001", "TEMPE", "P", "Th", "1:30 PM", "2:20 PM", 25, 14, "Soumya Indela", "N"),
        ("33699", 0, "1001", "TEMPE", "P", "T", "1:30 PM", "2:20 PM", 25, 22, "Soumya Indela", "N"),
        ("34346", 0, "1001", "TEMPE", "P", "F", "1:30 PM", "2:20 PM", 25, 23, "Soumya Indela", "N")],
    "CSE 330": [
        ("10904", 3, "1001", "TEMPE", "HY", "M", "1:30 PM", "2:45 PM", 180, 177, "Yeonjung Lee", "N"),
        ("15448", 3, "1004", "TEMPE", "HY", "W", "1:30 PM", "2:45 PM", 180, 171, "Ming Zhao", "N"),
        ("21668", 3, "1010", "TEMPE", "P", "T Th", "3:00 PM", "4:15 PM", 180, 174, "In Jung Kim", "N"),
        ("23642", 3, "2001", "ASUONLINE", "OL", "", None, None, 125, 102, "Zhichao Cao", "N"),
        ("14860", 0, "1001", "TEMPE", "P", "W", "12:20 PM", "1:10 PM", 90, 88, "Yeonjung Lee", "N"),
        ("15449", 0, "1004", "TEMPE", "P", "M", "12:20 PM", "1:10 PM", 85, 77, "Ming Zhao", "N"),
        ("18629", 0, "1004", "TEMPE", "HY", "", None, None, 95, 94, "Ming Zhao", "N"),
        ("21669", 0, "1010", "TEMPE", "P", "F", "12:20 PM", "1:10 PM", 90, 85, "In Jung Kim", "N"),
        ("23638", 0, "1001", "TEMPE", "HY", "", None, None, 90, 89, "Yeonjung Lee", "N"),
        ("23639", 0, "1010", "TEMPE", "HY", "", None, None, 90, 89, "In Jung Kim", "N"),
        ("23643", 0, "2001", "ASUONLINE", "OL", "", None, None, 125, 102, "Zhichao Cao", "N")],
    "MAT 343": [
        ("10215", 3, "1", "TEMPE", "P", "T Th", "10:30 AM", "11:45 AM", 92, 92, "Wenbo Tang", "N"),
        ("13480", 3, "1004", "TEMPE", "P", "T Th", "12:00 PM", "1:15 PM", 25, 25, "Eric Kostelich", "Y"),
        ("13481", 3, "6", "TEMPE", "P", "T Th", "1:30 PM", "2:45 PM", 67, 67, "Stefania Tracogna", "Y"),
        ("13482", 3, "9", "TEMPE", "P", "M W", "3:00 PM", "4:15 PM", 92, 92, "Rodrigo Platte", "N"),
        ("13483", 3, "12", "TEMPE", "P", "M W", "1:30 PM", "2:45 PM", 92, 92, "Juan Lopez", "N"),
        ("16898", 3, "1015", "TEMPE", "P", "T Th", "12:00 PM", "1:15 PM", 92, 92, "Alex Mahalov", "N"),
        ("20822", 3, "7102", "TEMPE", "P", "M W F", "12:20 PM", "1:10 PM", 92, 91, "Mir Zia Mahmood", "N"),
        ("22945", 3, "3005", "POLY", "P", "M W", "4:30 PM", "5:45 PM", 50, 26, "Katherine Czeranko", "N"),
        ("26393", 3, "1051", "TEMPE", "P", "T Th", "1:30 PM", "2:45 PM", 65, 65, "Dilruba Sofia", "N"),
        ("27382", 3, "7303", "ASUONLINE", "OL", "", None, None, 110, 54, "Mir Zia Mahmood", "N"),
        ("33498", 3, "7103", "TEMPE", "P", "M W", "3:00 PM", "4:15 PM", 92, 91, "Juan Lopez", "N")],
    "PHY 132": [
        (n, 1, n, "TEMPE", "P", d, a, b, 24, e, "", "N") for n, d, a, b, e in [
            ("10253", "F", "8:00 AM", "9:50 AM", 24), ("10254", "F", "12:00 PM", "1:50 PM", 24),
            ("10257", "Th", "8:00 AM", "9:50 AM", 24), ("10258", "T", "10:00 AM", "11:50 AM", 24),
            ("10259", "T", "12:00 PM", "1:50 PM", 24), ("11544", "T", "4:00 PM", "5:50 PM", 24),
            ("11852", "T", "8:00 AM", "9:50 AM", 23), ("11922", "Th", "10:00 AM", "11:50 AM", 24),
            ("12536", "W", "8:00 AM", "9:50 AM", 24), ("12912", "W", "12:00 PM", "1:50 PM", 24),
            ("12914", "W", "4:00 PM", "5:50 PM", 24), ("33826", "Th", "4:00 PM", "5:50 PM", 24)]],
}
TODAY = "2026-12-29"


def record(row):
    nbr, units, group, loc, mode, days, start, end, cap, tot, teacher, reserved = row
    hybrid = mode == "HY" and days  # hybrid lectures list a second, blank meeting
    return {"DAYLIST": [days] + (["&nbsp;"] if hybrid else []),
            "seatInfo": {"ENRL_CAP": cap, "ENRL_TOT": tot},
            "CLAS": {"CLASSNBR": nbr, "UNITSMAXIMUM": str(units), "ASSOCIATEDCLASS": group,
                     "LOCATION": loc, "INSTRUCTIONMODE": mode, "CLASSSTAT": "A",
                     "SESSIONCODE": "C", "STARTTIMES": [start] + ([None] if hybrid else []),
                     "ENDTIMES": [end] + ([None] if hybrid else []),
                     "INSTRUCTORSLIST": [teacher] if teacher else None,
                     "HASACTIVERESERVEDSEATS": reserved, "ENROLLDEADLINE": "2027-01-17 00:00:00.0",
                     "ENRLCAP": "999", "ENRLTOT": "0"}}  # stale numbers that must be ignored


def run(state=None, open_=(), full=(), extra=None, today=TODAY):
    rows = copy.deepcopy(SECTIONS)
    for course, row in (extra or {}).items():
        rows[course].append(row)
    data = {c: [s for s in (check.parse(c, record(r)) for r in rs) if s] for c, rs in rows.items()}
    for s in (s for secs in data.values() for s in secs):
        if s["nbr"] in open_:
            s["seats"] = 2
        if s["nbr"] in full:
            s["seats"] = 0
    now, plans = check.make_plans(data, today)
    for p in plans:
        p["full"] = [s for s in p["changes"] if s["seats"] == 0]
    alerts, new = check.decide(now, plans, state or {})
    for title, body, prio, _ in alerts:
        print(f"--- [{prio}] {title}\n{body}\n")
        assert title.isascii() and len(body.encode()) < 4096
    return alerts, new, plans


def test_as_of_today():
    print("### today")
    alerts, _, plans = run()
    assert not alerts and plans
    for p in plans[:8]:
        print(p["kind"], p["days"], [(s["course"], s["nbr"], s["seats"]) for s in p["changes"]])
    assert plans[0]["freed"] == ["F"]


def test_free_friday_then_quiet():
    print("### 16898 opens")
    alerts, state, _ = run(open_={"16898"})
    assert len(alerts) == 1 and "Fridays off" in alerts[0][0] and alerts[0][2] == "urgent"
    body = alerts[0][1]
    assert body.index("16898") < body.index("14960") and "Fri: OFF" in body
    assert not run(state, open_={"16898"})[0]            # no repeat while it's still open
    assert not run(state, open_={"16898", "13480"})[0]   # equal option, already told
    _, gone, _ = run(state)
    assert run(gone, open_={"16898"})[0]                 # closed, then reopened


def test_backup():
    print("### both noon sections open")
    alerts, _, _ = run(open_={"16898", "13480"})
    assert "Backup" in alerts[0][1] and "13480" in alerts[0][1].split("Backup")[1]


def test_first_step():
    print("### 16898 opens but Monday recitation is full")
    alerts, state, _ = run(open_={"16898"}, full={"14960"})
    assert len(alerts) == 1 and "Step 1 of 2" in alerts[0][0]
    assert not run(state, open_={"16898"}, full={"14960"})[0]
    assert "Fridays off" in run(state, open_={"16898"})[0][0][0]


def test_long_chain():
    print("### 13483 opens")
    alerts, _, _ = run(open_={"13483"})
    assert alerts and "Go in this order" in alerts[0][1]


def test_icourse():
    print("### Physics lab iCourse opens")
    row = ("99999", 1, "99999", "ICOURSE", "OL", "", None, None, 30, 10, "", "N")
    alerts, state, _ = run(extra={"PHY 132": row})
    assert alerts and alerts[0][0] == "A lighter week is open" and alerts[0][2] == "default"
    assert run(state, extra={"PHY 132": row}, open_={"16898"})[0][0][2] == "urgent"


def test_after_deadline():
    assert not run(open_={"16898"}, today="2027-01-18")[0]


def test_ignores_other_campuses():
    ids = {i for p in run()[2] for i in p["ids"]}
    assert not ids & {"22945", "27382", "23642", "21669"}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
