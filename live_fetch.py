"""
live_fetch.py
=============
Best-effort LIVE PhD listings pulled from the web at run time.

Honest limitations (read these):
- There is no clean, free, official API for "all funded PhD programs", so this
  scrapes a public listing site (FindAPhD). Scrapers are inherently fragile:
  the site's HTML can change, it may rate-limit or block automated requests,
  and results carry only basic fields (title, institution, deadline, link).
- Treat live results as a SUPPLEMENT to the curated database, not a replacement.
- Everything is wrapped so a failure NEVER breaks the app: on any problem the
  functions return an empty list plus a human-readable error string.

Requires internet. Uses only `requests` + `beautifulsoup4` (already in
requirements.txt). No browser/Selenium needed.
"""

from datetime import date
import re

try:
    import requests
    from bs4 import BeautifulSoup
    _DEPS_OK = True
except Exception:  # pragma: no cover
    _DEPS_OK = False

import date_engine as de

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

FINDAPHD_BASE = "https://www.findaphd.com"
FINDAPHD_SEARCH = FINDAPHD_BASE + "/phds/"


def _clean(text):
    return re.sub(r"\s+", " ", (text or "")).strip()


def _parse_findaphd(html, max_results):
    """Defensive parse of FindAPhD search HTML into normalized records.

    The site changes often, so we try several selector strategies and skip
    anything we can't read instead of failing.
    """
    soup = BeautifulSoup(html, "html.parser")
    results = []

    # Strategy: each result is an anchor whose href points at a specific PhD.
    anchors = soup.select('a[href*="/phds/project/"]') or soup.select(
        'a[href*="/phds/"]'
    )

    seen = set()
    for a in anchors:
        href = a.get("href", "")
        if not href or "/phds/project/" not in href:
            continue
        title = _clean(a.get_text())
        if not title or len(title) < 6:
            continue
        link = href if href.startswith("http") else FINDAPHD_BASE + href
        if link in seen:
            continue
        seen.add(link)

        # Walk up to the surrounding card to look for institution / deadline.
        card = a
        for _ in range(4):
            if card.parent is not None:
                card = card.parent
            else:
                break
        card_text = _clean(card.get_text(" ")) if card else ""

        inst = ""
        inst_el = card.select_one('[class*="institution"], [class*="University"], [class*="instWrapper"]') if card else None
        if inst_el:
            inst = _clean(inst_el.get_text())

        deadline = ""
        mdl = re.search(r"(\d{1,2}\s+\w+\s+\d{4})", card_text)  # e.g. 15 January 2027
        if mdl:
            deadline = mdl.group(1)

        results.append(
            {
                "university": inst or "See listing",
                "country": "",
                "region": "",
                "program": title,
                "intake_semester": "Live listing",
                "application_deadline": deadline or "Check listing",
                "application_start": "",
                "decision_notification": "",
                "program_start_date": "",
                "fully_funded": "See listing",
                "stipend": "See listing",
                "application_fee": "",
                "cost_of_living": "",
                "accommodation_provided": "",
                "assistantship": "",
                "ielts_required": "",
                "gre_required": "",
                "recommendations": "",
                "masters_score": "",
                "bachelors_score": "",
                "reputation": "",
                "ranking": "",
                "research_recognition": "",
                "research_assistance": "",
                "notes": "Pulled live from FindAPhD. Verify all details on the listing.",
                "website": link,
                "data_source": "Live (FindAPhD)",
                "_live": True,
            }
        )
        if len(results) >= max_results:
            break

    return results


def search_live(keywords="", max_results=25, timeout=15):
    """
    Fetch live PhD listings.

    Returns (results, error_message). On success error_message is "".
    On any failure results is [] and error_message explains what happened.
    """
    if not _DEPS_OK:
        return [], (
            "Live fetch needs the 'requests' and 'beautifulsoup4' packages. "
            "Run: pip install -r requirements.txt"
        )

    params = {}
    if keywords:
        params["Keywords"] = keywords

    try:
        resp = requests.get(
            FINDAPHD_SEARCH, params=params, headers=_HEADERS, timeout=timeout
        )
    except requests.exceptions.Timeout:
        return [], f"The request timed out after {timeout}s. Try again or check your connection."
    except requests.exceptions.RequestException as e:
        return [], f"Network error while fetching live data: {e}"

    if resp.status_code != 200:
        return [], (
            f"The source returned HTTP {resp.status_code}. It may be blocking "
            "automated requests right now. The curated data below is unaffected."
        )

    try:
        results = _parse_findaphd(resp.text, max_results)
    except Exception as e:  # never let a parse error escape
        return [], f"Couldn't read the page layout (the site may have changed): {e}"

    if not results:
        return [], (
            "Connected, but found no listings to parse. The site layout may have "
            "changed, or the search returned nothing. Try different keywords."
        )

    # Attach the same date-engine fields so live rows behave like curated ones.
    enriched = []
    for r in results:
        e = de.enrich(r)
        e["_live"] = True
        enriched.append(e)
    return enriched, ""
