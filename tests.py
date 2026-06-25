"""
tests.py
========
Entrance-test guidance for the tracker.

Honest model (verified against current ETS/IELTS info, 2026):
- For the global programs in this dataset, admission rests on the GRE plus an
  English test (IELTS or TOEFL). Almost all of these are **on-demand** — there
  is NO single national "exam date" or "exam application deadline". You book a
  slot whenever you like; the real deadline is self-imposed: sit the test early
  enough that valid scores reach the program before ITS deadline.
- The ONE exception is the GRE *Subject* Tests, which run in a few fixed
  two-week windows each year (only relevant if a program asks for one).

So rather than fabricating dates, for each program this module reports:
  • which tests are required (from the program's own GRE/English fields),
  • how each test is scheduled + how long scores stay valid,
  • a computed "complete your test by" date derived from the program's
    next deadline (so it stays correct as the date engine rolls deadlines).

All facts below should be re-verified on the official sites before you rely on
them for an application — test policies and fixed windows change.
"""

from datetime import date, timedelta

# Days before the program deadline you should have FINISHED testing, to allow
# score reporting + a safety margin (GRE official scores ~8-10 days; add buffer).
REPORT_BUFFER_DAYS = 21
# When to realistically start prep / booking before the deadline.
PREP_LEAD_DAYS = 120

OFFICIAL = {
    "gre": "https://www.ets.org/gre",
    "gre_subject": "https://www.ets.org/gre/test-takers/subject-tests.html",
    "toefl": "https://www.ets.org/toefl",
    "ielts": "https://www.ielts.org",
    "duolingo": "https://englishtest.duolingo.com",
    "pte": "https://www.pearsonpte.com",
}

# Reference catalog. `scheduling` describes WHEN you can sit the test.
TEST_CATALOG = {
    "gre_general": {
        "name": "GRE General Test",
        "kind": "Aptitude",
        "scheduling": "On-demand, year-round (test centres daily; at-home 24/7). No fixed exam date.",
        "validity": "5 years from test date",
        "reporting": "Official scores in ~8–10 days",
        "retake": "Once every 21 days, up to 5× per rolling 12 months",
        "fee_approx": "≈ US$220 (varies by country)",
        "url": OFFICIAL["gre"],
        "fixed_windows": None,
        "note": "Take it ~4–6 months before your earliest deadline to allow prep and a possible retake.",
    },
    "gre_subject": {
        "name": "GRE Subject Test (Physics / Math / Chemistry / Psychology)",
        "kind": "Aptitude (subject)",
        "scheduling": "FIXED windows only, ~3 times/year, at test centres (not at-home).",
        "validity": "5 years from test date",
        "reporting": "Scores ~5 weeks after the test",
        "retake": "Only at the next scheduled window",
        "fee_approx": "≈ US$150 (varies)",
        "url": OFFICIAL["gre_subject"],
        # These change yearly — verify on ETS. As-of June 2026:
        "fixed_windows": [
            "Apr 20 – May 3, 2026 (scores ~May 11, 2026)",
        ],
        "note": "Only needed if a specific program requests it. Confirm the current windows on ETS.",
    },
    "ielts": {
        "name": "IELTS Academic",
        "kind": "English proficiency",
        "scheduling": "Frequent fixed sittings — up to ~4 dates/month (paper & computer-delivered).",
        "validity": "2 years from result date",
        "reporting": "Computer-delivered ~3–5 days; paper ~13 days",
        "retake": "No limit; 'One Skill Retake' available at many centres",
        "fee_approx": "≈ US$245–260 (varies by country)",
        "url": OFFICIAL["ielts"],
        "fixed_windows": None,
        "note": "Pick any available sitting that lands before your 'test by' date below.",
    },
    "toefl": {
        "name": "TOEFL iBT",
        "kind": "English proficiency",
        "scheduling": "On-demand — 170+ centre dates/year + Home Edition 24/7. New 1–6 scale since Jan 21, 2026.",
        "validity": "2 years from test date",
        "reporting": "Official scores ~72 hours (3 days)",
        "retake": "Wait 3 days between attempts; no overall cap",
        "fee_approx": "≈ US$200–325 (varies by country)",
        "url": OFFICIAL["toefl"],
        "fixed_windows": None,
        "note": "Accepted by most programs as an alternative to IELTS — check which the program prefers.",
    },
}

# Optional alternatives some programs accept (kept brief, reference only).
ALT_ENGLISH = {
    "duolingo": ("Duolingo English Test", "On-demand online; results ~2 days; valid 2 years", OFFICIAL["duolingo"]),
    "pte": ("PTE Academic", "On-demand year-round; results often <48h; valid 2 years", OFFICIAL["pte"]),
}


def _has_band(value):
    """True if an IELTS/English field carries a real requirement (a number)."""
    if not value:
        return False
    return any(ch.isdigit() for ch in str(value))


def required_tests(program):
    """
    Decide which tests a program needs from its own fields.
    Returns a list of dicts: {key, requirement, detail} where requirement is
    'Required' / 'Optional' / 'Recommended'.
    """
    out = []

    gre = str(program.get("gre_required", "")).strip().lower()
    if "not" in gre and "require" in gre:
        gre_req = None
    elif "option" in gre:
        gre_req = "Optional"
    elif "require" in gre or gre in ("yes", "y"):
        gre_req = "Required"
    elif gre:
        gre_req = "Check program"
    else:
        gre_req = None
    if gre_req:
        out.append({"key": "gre_general", "requirement": gre_req,
                    "detail": f"Program field says GRE: {program.get('gre_required')}"})

    # English proficiency: a band implies a required English test (IELTS or TOEFL).
    band = program.get("ielts_required", "")
    if _has_band(band):
        out.append({"key": "ielts", "requirement": "Required",
                    "detail": f"Minimum IELTS band ≈ {band} (TOEFL usually accepted as an alternative)"})
        out.append({"key": "toefl", "requirement": "Alternative",
                    "detail": "Accepted in place of IELTS by most programs — confirm on the program page"})

    return out


def _iso(d):
    return d.isoformat() if d else None


def timing_plan(next_deadline_iso):
    """
    From a program's next deadline, derive when to finish testing and when to
    start prepping. Returns {} if there's no dated deadline (rolling/unknown).
    """
    if not next_deadline_iso or next_deadline_iso in ("—", ""):
        return {}
    try:
        deadline = date.fromisoformat(next_deadline_iso)
    except ValueError:
        return {}
    test_by = deadline - timedelta(days=REPORT_BUFFER_DAYS)
    prep_from = deadline - timedelta(days=PREP_LEAD_DAYS)
    today = date.today()
    return {
        "deadline": _iso(deadline),
        "test_by": _iso(test_by),
        "test_by_days": (test_by - today).days,
        "prep_from": _iso(prep_from),
        "prep_overdue": prep_from < today,
    }


def plan_for(program):
    """Convenience: tests + timing for one (enriched) program."""
    return {
        "tests": required_tests(program),
        "timing": timing_plan(program.get("_next_deadline")),
    }
