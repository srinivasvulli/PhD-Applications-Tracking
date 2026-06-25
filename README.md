# 🎓 Global PhD Application Tracker

A **Streamlit** dashboard for finding and tracking PhD programs that stays **current on every run**. The curated database has fixed deadlines and cycle labels, but the app recomputes all dates against **today** each time you launch it — so nothing reads as stale. It also includes an optional **best-effort live web fetch** for fresh listings.

![Status](https://img.shields.io/badge/status-active-success)
![Stack](https://img.shields.io/badge/stack-Python%20%2B%20Streamlit-blue)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

---

## What "always current" means here

Earlier the app read a static JSON snapshot, so deadlines like `2025-12-15` and a frozen "Fall 2026" cycle kept showing long after they passed. That's now fixed by `date_engine.py`, which on **every run**:

- **Projects each deadline to its next real occurrence** relative to today.
- **Flags recently-closed intakes** (within 60 days) as 🔴 *Closed (recently)* — but still shows the next opening date.
- **Rolls older deadlines forward** to the next cycle and treats them as upcoming.
- **Advances the cycle label's year** (e.g. `Fall 2026` → `Fall 2027`) so it always names the next real intake.
- Tags every program 🟢 Open / 🟡 Closing soon / 🔴 Recently closed / 🔄 Rolling, with a live "days left" count.

No internet is needed for any of this — it's pure date math, so it's reliable and never breaks.

### Live web fetch (beta, optional)

The **🌐 Live** tab pulls fresh PhD listings from the web (FindAPhD) on demand. This is **best-effort**: it needs internet, can break when the site changes its layout or blocks automated requests, and returns only basic fields (title, institution, deadline, link). It's a supplement to the curated data, not a replacement — and if it fails, it shows a clear message and the rest of the app keeps working.

> Why not fully automatic live data for everything? There's no clean, free, official API for "all funded PhD programs worldwide." That information lives on hundreds of individual university pages, so a reliable full auto-refresh isn't realistic. The date engine is what keeps the curated data trustworthy and current; the live tab is a bonus.

## Entrance tests

Each program in **Browse** shows which standardized tests it needs (derived from its own GRE/English fields), how each is scheduled, how long scores stay valid, and a **"complete your test by" date computed from that program's deadline**.

A key honest point: for these global programs the relevant tests — **GRE General, IELTS, TOEFL** — are **on-demand**, so there is no single national exam date or exam application deadline. You book a slot whenever you like; the only hard deadline is getting valid scores to the program in time. The **one exception** is the **GRE Subject tests**, which run in a few fixed two-week windows a year (shown in the Tests tab). Always confirm current dates and which test a program accepts on the official ETS/IELTS sites — these change.

---

## Quick start

```bash
pip install -r requirements.txt
streamlit run phd_tracker_with_semesters.py
```

Opens at `http://localhost:8501`. To rebuild/extend the curated database:

```bash
python generate_semester_database.py
```

---

## Project structure

```
phd-tracker-global/
├── README.md
├── LICENSE
├── .gitignore
├── requirements.txt
├── phd_tracker_with_semesters.py     # the Streamlit app (5 tabs)
├── date_engine.py                    # ← recomputes deadlines/cycles vs today
├── live_fetch.py                     # ← optional best-effort web fetch
├── tests.py                          # ← entrance-test requirements & timing
├── generate_semester_database.py     # builds the curated database
├── phd_database_with_semesters.json  # 199 curated programs
└── SEMESTER_GUIDE.md                 # notes on intake periods
```

---

## Tabs

1. **Browse** — every program with a status badge, next deadline, and days left; expand for full funding/requirements detail.
2. **By Cycle** — grouped by the auto-advanced intake cycle, with nearest deadlines.
3. **Charts** — counts by status, cycle, country, and funding.
4. **Export** — download the filtered list (with computed `status`, `next_deadline`, `days_until`) as CSV or JSON.
5. **Live (beta)** — fetch fresh listings from the web by keyword.
6. **Tests** — entrance-test reference (GRE, GRE Subject, IELTS, TOEFL): scheduling, validity, fees, official links.

---

## Notes

- The bundled curated data is compiled from public sources. **Always confirm deadlines and requirements on each program's official page** before applying.
- The `.gitignore` keeps virtual environments out of the repo — that's what bloated the original folder to 160 MB. Anyone cloning just runs `pip install -r requirements.txt`.

---

## License

MIT — see [LICENSE](./LICENSE).
