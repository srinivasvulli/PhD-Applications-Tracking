"""
date_engine.py
==============
Makes the tracker *current on every run*. The curated database stores fixed
deadlines (e.g. "2025-12-15") and fixed cycle labels (e.g. "Fall 2026"). Those
freeze in time. This module recomputes everything relative to **today**:

- An annual deadline is projected to its NEXT real occurrence.
- A deadline that passed *recently* (within GRACE_DAYS) is marked "Closed
  (recently)" but still shows the next opening date.
- A deadline that passed longer ago is rolled forward to the next cycle.
- The cycle label's year ("Fall 2026") is advanced by the same number of years
  the deadline rolled, so it always names the next real intake.

Pure functions, no Streamlit, no internet -> easy to test and always reliable.
"""

from datetime import date, datetime
import re

# A deadline counts as "recently closed" for this many days after it passes.
GRACE_DAYS = 60
# Inside this many days, an open deadline is flagged "Closing soon".
CLOSING_SOON_DAYS = 30

# Status codes and how they present.
STATUS_META = {
    "open":          {"icon": "🟢", "label": "Open"},
    "closing":       {"icon": "🟡", "label": "Closing soon"},
    "closed_recent": {"icon": "🔴", "label": "Closed (recently)"},
    "rolling":       {"icon": "🔄", "label": "Rolling intake"},
    "unknown":       {"icon": "⚪", "label": "Check website"},
}

_ROLLING_WORDS = {"rolling", "varies", "open", "continuous", "check website", ""}


def _safe_date(year, month, day):
    """Build a date, nudging Feb 29 -> Feb 28 in non-leap years."""
    try:
        return date(year, month, day)
    except ValueError:
        if month == 2 and day == 29:
            return date(year, 2, 28)
        raise


def _roll_cycle_label(label, years_added):
    """'Fall 2026' + 1 -> 'Fall 2027'. Leaves text without a year untouched."""
    if not label:
        return label
    m = re.search(r"(19|20)\d{2}", label)
    if not m or years_added == 0:
        return label
    old_year = int(m.group())
    return label[: m.start()] + str(old_year + years_added) + label[m.end():]


def resolve_deadline(raw_deadline, intake_label, today=None):
    """
    Return a dict describing the deadline relative to `today`:

    {
      status, status_icon, status_label,
      next_deadline (date|None), next_deadline_str,
      days_until (int|None),
      closed_on (date|None),         # only for closed_recent
      display_cycle (str),           # year-advanced intake label
      raw (str),
    }
    """
    today = today or date.today()
    raw = (raw_deadline or "").strip()

    base = {
        "raw": raw,
        "closed_on": None,
        "next_deadline": None,
        "next_deadline_str": "—",
        "days_until": None,
    }

    # Rolling / non-dated deadlines: always open, label unchanged.
    low = raw.lower()
    if low in _ROLLING_WORDS or "rolling" in low or "continuous" in low:
        base.update(
            status="rolling",
            status_icon=STATUS_META["rolling"]["icon"],
            status_label=STATUS_META["rolling"]["label"],
            display_cycle=intake_label,
        )
        return base

    # Parse an explicit YYYY-MM-DD; anything else -> unknown.
    try:
        d = datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        base.update(
            status="unknown",
            status_icon=STATUS_META["unknown"]["icon"],
            status_label=STATUS_META["unknown"]["label"],
            display_cycle=intake_label,
        )
        return base

    m, day, orig_year = d.month, d.day, d.year
    this_year = _safe_date(today.year, m, day)

    if this_year >= today:
        # Next occurrence is this calendar year.
        effective = this_year
        years_added = today.year - orig_year
        days = (effective - today).days
        status = "closing" if days <= CLOSING_SOON_DAYS else "open"
        closed_on = None
    else:
        gap = (today - this_year).days
        next_year = _safe_date(today.year + 1, m, day)
        if gap <= GRACE_DAYS:
            # Recently closed: surface it, but point at the next opening.
            status = "closed_recent"
            closed_on = this_year
            effective = next_year
            years_added = (today.year + 1) - orig_year
            days = (next_year - today).days
        else:
            # Long past: roll forward to next cycle, treat as upcoming.
            closed_on = None
            effective = next_year
            years_added = (today.year + 1) - orig_year
            days = (next_year - today).days
            status = "closing" if days <= CLOSING_SOON_DAYS else "open"

    base.update(
        status=status,
        status_icon=STATUS_META[status]["icon"],
        status_label=STATUS_META[status]["label"],
        next_deadline=effective,
        next_deadline_str=effective.isoformat(),
        days_until=days,
        closed_on=closed_on,
        display_cycle=_roll_cycle_label(intake_label, years_added),
    )
    return base


def enrich(program, today=None):
    """Return a copy of `program` with computed `_*` fields attached."""
    today = today or date.today()
    info = resolve_deadline(
        program.get("application_deadline", ""),
        program.get("intake_semester", ""),
        today,
    )
    out = dict(program)
    out["_status"] = info["status"]
    out["_status_icon"] = info["status_icon"]
    out["_status_label"] = info["status_label"]
    out["_next_deadline"] = info["next_deadline_str"]
    out["_days_until"] = info["days_until"]
    out["_closed_on"] = info["closed_on"].isoformat() if info["closed_on"] else None
    out["_display_cycle"] = info["display_cycle"]
    # A sort key: soonest real deadline first; rolling/unknown go last.
    out["_sort_key"] = info["days_until"] if info["days_until"] is not None else 10**6
    return out


def enrich_all(programs, today=None):
    today = today or date.today()
    return [enrich(p, today) for p in programs]


def summarize(programs):
    """Counts by status across an already-enriched list."""
    counts = {k: 0 for k in STATUS_META}
    for p in programs:
        counts[p.get("_status", "unknown")] = counts.get(p.get("_status", "unknown"), 0) + 1
    return counts
