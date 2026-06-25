"""
🌍📅 GLOBAL PhD APPLICATION TRACKER
Always current: deadlines and intake cycles are recomputed against TODAY every
time you run the app (see date_engine.py). Includes an optional best-effort
LIVE web fetch (see live_fetch.py).
"""

import streamlit as st
import pandas as pd
import json
import os
from datetime import date, datetime

import date_engine as de
import live_fetch as lf
import tests as T

# ============================================================================
# PAGE CONFIGURATION
# ============================================================================

st.set_page_config(
    page_title="PhD Tracker - Always Current",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
    <style>
    .big-title { font-size: 44px; font-weight: bold; text-align: center;
        color: #1f77b4; margin-bottom: 6px; }
    .subtitle { font-size: 18px; text-align: center; color: #666;
        margin-bottom: 14px; }
    .badge { padding: 2px 10px; border-radius: 12px; font-size: 13px;
        font-weight: 600; }
    </style>
""", unsafe_allow_html=True)

TODAY = date.today()

# ============================================================================
# DATA LOADING + DATE ENGINE (recompute every run)
# ============================================================================

@st.cache_data
def load_raw_database():
    database_file = "phd_database_with_semesters.json"
    if os.path.exists(database_file):
        with open(database_file, "r", encoding="utf-8") as f:
            return json.load(f)
    st.error("⚠️ Database file not found.")
    st.info("Run: python generate_semester_database.py")
    return []

# Enrichment depends on today's date, so key the cache on the date string.
@st.cache_data
def load_enriched(today_str):
    raw = load_raw_database()
    return de.enrich_all(raw, date.fromisoformat(today_str))

ALL_PROGRAMS = load_enriched(TODAY.isoformat())

def _generated_date():
    for p in ALL_PROGRAMS:
        if p.get("generated_date"):
            return p["generated_date"]
    return None

# ============================================================================
# HEADER
# ============================================================================

st.markdown('<p class="big-title">🎓 Global PhD Application Tracker</p>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Deadlines & cycles recomputed against today on every run</p>', unsafe_allow_html=True)

# Freshness banner
gen = _generated_date()
if gen:
    try:
        age = (TODAY - date.fromisoformat(gen)).days
        st.caption(
            f"📦 Curated list last generated **{gen}** ({age} days ago). "
            f"Deadlines below are auto-rolled to the next real cycle relative to "
            f"**today, {TODAY.isoformat()}** — so the dates stay current even though the list is fixed. "
            f"Use the **🌐 Live** tab to pull fresh listings from the web."
        )
    except ValueError:
        pass

counts = de.summarize(ALL_PROGRAMS)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Programs", len(ALL_PROGRAMS))
c2.metric("🟢 Open now", counts.get("open", 0))
c3.metric("🟡 Closing soon", counts.get("closing", 0))
c4.metric("🔴 Recently closed", counts.get("closed_recent", 0))

st.markdown("---")

# ============================================================================
# APPLICATION PERIOD (dynamic cycle labels)
# ============================================================================

st.markdown("## 📅 Application period & status")

all_cycles = sorted(set(p.get("_display_cycle", "") for p in ALL_PROGRAMS if p.get("_display_cycle")))

cc1, cc2 = st.columns([3, 1])
with cc1:
    selected_cycles = st.multiselect(
        "Intake cycle (auto-advanced to the next real intake):",
        options=all_cycles,
        default=st.session_state.get("cycle_select", []),
        help="These labels roll forward automatically based on today's date.",
    )
with cc2:
    st.metric("Cycles available", len(all_cycles))

# Status quick-filters (replace the old frozen Fall/Spring buttons)
st.markdown("**Quick status filter:**")
q1, q2, q3, q4 = st.columns(4)
if q1.button("🟢 Open now"):
    st.session_state.status_select = ["open"]; st.rerun()
if q2.button("🟡 Closing soon"):
    st.session_state.status_select = ["closing"]; st.rerun()
if q3.button("🔴 Recently closed"):
    st.session_state.status_select = ["closed_recent"]; st.rerun()
if q4.button("🔄 Show all"):
    st.session_state.status_select = []; st.rerun()

st.markdown("---")

# ============================================================================
# COUNTRY SELECTION
# ============================================================================

st.markdown("## 🌍 Countries")
all_countries = sorted(set(p["country"] for p in ALL_PROGRAMS if p.get("country")))
oc1, oc2 = st.columns([3, 1])
with oc1:
    selected_countries = st.multiselect(
        "Choose countries (leave empty for all):",
        options=all_countries, default=[],
        help=f"{len(all_countries)} countries available",
    )
with oc2:
    st.metric("Countries", len(all_countries))

st.markdown("---")

# ============================================================================
# SIDEBAR FILTERS
# ============================================================================

with st.sidebar:
    st.header("📊 Filters")

    all_fields = sorted(set(p["program"].replace(" PhD", "") for p in ALL_PROGRAMS if p.get("program")))
    selected_field = st.selectbox("Research Field", ["All Fields"] + all_fields)

    status_labels = {
        "open": "🟢 Open", "closing": "🟡 Closing soon",
        "closed_recent": "🔴 Recently closed", "rolling": "🔄 Rolling",
        "unknown": "⚪ Check website",
    }
    default_status = st.session_state.get("status_select", [])
    selected_statuses = st.multiselect(
        "Application status",
        options=list(status_labels.keys()),
        default=default_status,
        format_func=lambda k: status_labels[k],
    )

    funding_filter = st.radio("Funding Status", ["All", "Fully Funded Only"])
    gre_filter = st.radio("GRE Requirement", ["All", "Not Required", "Optional"])
    ranking_filter = st.selectbox("University Ranking",
                                  ["All", "Top 10", "Top 20", "Top 50", "Top 100"])

    st.markdown("---")
    st.markdown("### 📆 How dates work")
    st.info(
        f"Today is **{TODAY.isoformat()}**.\n\n"
        "Each program's stored deadline is projected to its **next real "
        "occurrence**. Recently-closed ones (within 60 days) are flagged "
        "**Closed** but still show the next opening. Older ones roll forward "
        "to the next cycle automatically."
    )

# ============================================================================
# APPLY FILTERS
# ============================================================================

def apply_all_filters(programs):
    f = list(programs)
    if selected_cycles:
        f = [p for p in f if p.get("_display_cycle") in selected_cycles]
    if selected_countries:
        f = [p for p in f if p.get("country") in selected_countries]
    if selected_field != "All Fields":
        f = [p for p in f if selected_field in p.get("program", "")]
    if selected_statuses:
        f = [p for p in f if p.get("_status") in selected_statuses]
    if funding_filter == "Fully Funded Only":
        f = [p for p in f if "Yes" in p.get("fully_funded", "")]
    if gre_filter == "Not Required":
        f = [p for p in f if "Not Required" in p.get("gre_required", "")]
    elif gre_filter == "Optional":
        f = [p for p in f if "Optional" in p.get("gre_required", "")]
    if ranking_filter != "All":
        f = [p for p in f if ranking_filter.replace(" ", "") in p.get("ranking", "")]
    return f

filtered_programs = apply_all_filters(ALL_PROGRAMS)

# ============================================================================
# STATISTICS BAR
# ============================================================================

st.markdown("### 📊 Filtered results")
fc = de.summarize(filtered_programs)
s1, s2, s3, s4, s5 = st.columns(5)
s1.metric("Found", len(filtered_programs))
s2.metric("Fully Funded", len([p for p in filtered_programs if "Yes" in p.get("fully_funded", "")]))
s3.metric("Countries", len(set(p.get("country") for p in filtered_programs)))
s4.metric("🟢 Open", fc.get("open", 0))
s5.metric("🟡 Closing", fc.get("closing", 0))

st.markdown("---")

# ============================================================================
# TABS
# ============================================================================

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    ["📋 Browse", "📅 By Cycle", "📊 Charts", "💾 Export", "🌐 Live (beta)", "🧪 Tests"]
)

# ---- TAB 1: BROWSE --------------------------------------------------------
with tab1:
    st.header(f"Browse ({len(filtered_programs)} results)")
    if not filtered_programs:
        st.warning("⚠️ No programs match your filters.")
        st.info("Try clearing the status filter or choosing different countries.")
    else:
        search_term = st.text_input("🔍 Search within results", "")
        display_programs = filtered_programs
        if search_term:
            s = search_term.lower()
            display_programs = [p for p in filtered_programs if
                                s in p.get("university", "").lower() or
                                s in p.get("program", "").lower() or
                                s in p.get("country", "").lower()]

        sort_option = st.radio("Sort by:",
            ["Deadline (soonest first)", "University", "Country"], horizontal=True)
        if sort_option == "Deadline (soonest first)":
            display_programs = sorted(display_programs, key=lambda x: x.get("_sort_key", 10**6))
        elif sort_option == "University":
            display_programs = sorted(display_programs, key=lambda x: x.get("university", ""))
        else:
            display_programs = sorted(display_programs, key=lambda x: x.get("country", ""))

        st.write(f"**Showing {len(display_programs)} programs**")

        for idx, prog in enumerate(display_programs):
            icon = prog.get("_status_icon", "")
            label = prog.get("_status_label", "")
            days = prog.get("_days_until")
            days_txt = f" · {days} days left" if isinstance(days, int) else ""
            funded = "✅ FUNDED" if "Yes" in prog.get("fully_funded", "") else ""

            with st.expander(
                f"{icon} {prog.get('university','?')} ({prog.get('country','?')}) — "
                f"{prog.get('program','?')}  ·  {label}{days_txt}  ·  "
                f"[{prog.get('_display_cycle','')}] {funded}",
                expanded=False,
            ):
                if prog.get("_status") == "closed_recent":
                    st.error(
                        f"🔴 This intake closed on **{prog.get('_closed_on')}**. "
                        f"Next opening: **{prog.get('_next_deadline')}**."
                    )
                elif prog.get("_status") in ("open", "closing"):
                    st.success(f"Next deadline: **{prog.get('_next_deadline')}** ({days} days from today).")
                elif prog.get("_status") == "rolling":
                    st.info("🔄 Rolling intake — applications accepted on an ongoing basis.")
                else:
                    st.warning("⚪ Deadline not dated — confirm on the official website.")

                ct1, ct2 = st.columns(2)
                with ct1:
                    st.markdown("**Application timeline**")
                    st.write(f"• Stored deadline: {prog.get('application_deadline','—')}")
                    st.write(f"• **Next deadline:** {prog.get('_next_deadline','—')}")
                    st.write(f"• Opens: {prog.get('application_start','Check website')}")
                    st.write(f"• Decision: {prog.get('decision_notification','Varies')}")
                    st.write(f"• Starts: {prog.get('program_start_date','Check website')}")
                with ct2:
                    st.markdown("**Program**")
                    st.write(f"• University: {prog.get('university','—')}")
                    st.write(f"• Country: {prog.get('country','—')}")
                    st.write(f"• Field: {prog.get('program','—')}")
                    st.write(f"• Ranking: {prog.get('reputation', prog.get('ranking','—'))}")

                st.markdown("---")
                cl, cr = st.columns(2)
                with cl:
                    st.markdown("#### 💰 Funding & costs")
                    st.write(f"• Fully funded: {prog.get('fully_funded','—')}")
                    st.write(f"• Stipend: {prog.get('stipend','—')}")
                    st.write(f"• App fee: {prog.get('application_fee','—')}")
                    st.write(f"• Living cost: {prog.get('cost_of_living','—')}")
                    st.write(f"• Housing: {prog.get('accommodation_provided','—')}")
                    st.write(f"• Assistantship: {prog.get('assistantship','—')}")
                    st.markdown("#### 📝 Requirements")
                    st.write(f"• IELTS: {prog.get('ielts_required','—')}")
                    st.write(f"• GRE: {prog.get('gre_required','—')}")
                    st.write(f"• Recommendations: {prog.get('recommendations','—')}")
                with cr:
                    st.markdown("#### 🎓 Academic")
                    st.write(f"• Master's: {prog.get('masters_score','—')}")
                    st.write(f"• Bachelor's: {prog.get('bachelors_score','—')}")
                    st.markdown("#### 🔬 Research")
                    st.write(f"• Recognition: {prog.get('research_recognition','—')}")
                    st.write(f"• Support: {prog.get('research_assistance','—')}")
                    st.markdown("#### ℹ️ Notes")
                    st.write(prog.get("notes", "Verify details on the official website."))
                    if prog.get("website"):
                        st.markdown(f"[🔗 Official page]({prog['website']})")

                st.markdown("---")
                st.markdown("#### 🧪 Entrance tests")
                _plan = T.plan_for(prog)
                if _plan["tests"]:
                    for _t in _plan["tests"]:
                        _meta = T.TEST_CATALOG[_t["key"]]
                        st.markdown(f"**{_meta['name']}** — _{_t['requirement']}_")
                        st.write(f"• Scheduling: {_meta['scheduling']}")
                        st.write(f"• Validity: {_meta['validity']} · Scores: {_meta['reporting']}")
                        if _meta.get("fixed_windows"):
                            st.write(f"• Fixed windows: {'; '.join(_meta['fixed_windows'])}")
                        st.write(f"• {_t['detail']}")
                        st.markdown(f"• [Official site]({_meta['url']})")
                else:
                    st.write("No standardized test indicated — confirm requirements on the official page.")

                _tm = _plan["timing"]
                if _tm:
                    flag = "⚠️ start prepping now" if _tm.get("prep_overdue") else "on track"
                    st.info(
                        f"⏱️ For the **{_tm['deadline']}** deadline: finish testing by "
                        f"**{_tm['test_by']}** ({_tm['test_by_days']} days from today); "
                        f"begin prep around **{_tm['prep_from']}** ({flag}). "
                        "GRE/IELTS/TOEFL are on-demand — book a slot early; the only hard "
                        "deadline is the program's."
                    )
                else:
                    st.caption("Rolling/undated deadline — sit your tests well before you apply.")

# ---- TAB 2: BY CYCLE ------------------------------------------------------
with tab2:
    st.header("By intake cycle")
    if filtered_programs:
        groups = {}
        for p in filtered_programs:
            groups.setdefault(p.get("_display_cycle", "Other"), []).append(p)
        for cycle in sorted(groups):
            rows = groups[cycle]
            funded = len([p for p in rows if "Yes" in p.get("fully_funded", "")])
            countries = sorted(set(p.get("country") for p in rows))
            with st.expander(f"📅 {cycle} — {len(rows)} programs", expanded=True):
                m1, m2, m3 = st.columns(3)
                m1.metric("Programs", len(rows))
                m2.metric("Fully funded", funded)
                m3.metric("Countries", len(countries))
                soon = sorted([p for p in rows if isinstance(p.get("_days_until"), int)],
                              key=lambda x: x["_days_until"])[:3]
                if soon:
                    st.markdown("**Nearest deadlines:**")
                    for p in soon:
                        st.write(f"• {p.get('university')}: {p.get('_next_deadline')} ({p['_days_until']} days)")
                st.markdown(f"**Countries:** {', '.join(countries)}")
    else:
        st.info("No data for current filters.")

# ---- TAB 3: CHARTS --------------------------------------------------------
with tab3:
    st.header("Visual analytics")
    if filtered_programs:
        df = pd.DataFrame(filtered_programs)
        a, b = st.columns(2)
        with a:
            st.subheader("By status")
            st.bar_chart(df["_status_label"].value_counts())
            st.subheader("By country")
            st.bar_chart(df["country"].value_counts())
        with b:
            st.subheader("By cycle")
            st.bar_chart(df["_display_cycle"].value_counts())
            st.subheader("Funding")
            st.bar_chart(df["fully_funded"].value_counts())
    else:
        st.info("No data for current filters.")

# ---- TAB 4: EXPORT --------------------------------------------------------
with tab4:
    st.header("Export")
    if filtered_programs:
        df_export = pd.DataFrame(filtered_programs)
        cols = ["university", "country", "program", "_display_cycle", "_status_label",
                "_next_deadline", "_days_until", "application_deadline",
                "fully_funded", "stipend", "application_fee", "ielts_required",
                "gre_required", "recommendations", "ranking", "website"]
        df_export = df_export[[c for c in cols if c in df_export.columns]].rename(
            columns={"_display_cycle": "intake_cycle", "_status_label": "status",
                     "_next_deadline": "next_deadline", "_days_until": "days_until",
                     "application_deadline": "stored_deadline"})
        e1, e2 = st.columns(2)
        fname = f"phd_programs_{len(filtered_programs)}"
        with e1:
            st.download_button("📥 Download CSV", df_export.to_csv(index=False),
                               file_name=fname + ".csv", mime="text/csv")
        with e2:
            st.download_button("📥 Download JSON",
                               df_export.to_json(orient="records", indent=2),
                               file_name=fname + ".json", mime="application/json")
        st.dataframe(df_export, use_container_width=True, height=420)
    else:
        st.info("No data to export.")

# ---- TAB 5: LIVE (beta) ---------------------------------------------------
with tab5:
    st.header("🌐 Live listings (beta)")
    st.warning(
        "Best-effort: this pulls fresh PhD listings from the web (FindAPhD) at "
        "run time. It needs internet, can break when the site changes, and "
        "returns only basic fields. It does **not** replace the curated data above."
    )
    lv1, lv2 = st.columns([3, 1])
    with lv1:
        kw = st.text_input("Keywords", value="machine learning",
                           help="e.g. 'data science', 'remote sensing', 'statistics'")
    with lv2:
        n = st.number_input("Max results", 5, 50, 25, step=5)

    if st.button("🔄 Fetch live listings"):
        with st.spinner("Contacting the web…"):
            results, err = lf.search_live(kw, max_results=int(n))
        if err:
            st.error(err)
            st.caption("Nothing else broke — the curated tabs above still work normally.")
        else:
            st.success(f"Fetched {len(results)} live listings.")
            for r in results:
                icon = r.get("_status_icon", "")
                with st.expander(f"{icon} {r.get('program','(untitled)')} — {r.get('university','')}"):
                    st.write(f"• Deadline (raw): {r.get('application_deadline','—')}")
                    if r.get("_next_deadline") and r.get("_next_deadline") != "—":
                        st.write(f"• Next deadline: {r.get('_next_deadline')} ({r.get('_days_until')} days)")
                    st.write(f"• Source: {r.get('data_source','')}")
                    if r.get("website"):
                        st.markdown(f"[🔗 Open listing]({r['website']})")
    st.caption(
        "Tip: if you hit an HTTP 403/blocked error, the site is refusing automated "
        "requests at the moment. The curated database is unaffected."
    )

# ---- TAB 6: TESTS REFERENCE ----------------------------------------------
with tab6:
    st.header("🧪 Entrance tests — reference")
    st.info(
        "For the programs in this tracker, admission rests on the **GRE** plus an "
        "**English test (IELTS or TOEFL)**. Important: with one exception, these are "
        "**on-demand** — there is no single national exam date or exam application "
        "deadline. You book a slot whenever you like; the real deadline is making sure "
        "valid scores reach each program before **its** deadline (see the per-program "
        "‘complete testing by’ date in the Browse tab)."
    )

    for key in ["gre_general", "gre_subject", "ielts", "toefl"]:
        m = T.TEST_CATALOG[key]
        with st.expander(f"{m['name']}  ·  {m['kind']}", expanded=(key == "gre_general")):
            st.write(f"• **Scheduling:** {m['scheduling']}")
            if m.get("fixed_windows"):
                st.write(f"• **Fixed windows (verify on ETS):** {'; '.join(m['fixed_windows'])}")
            st.write(f"• **Score validity:** {m['validity']}")
            st.write(f"• **Score reporting:** {m['reporting']}")
            st.write(f"• **Retakes:** {m['retake']}")
            st.write(f"• **Fee (approx):** {m['fee_approx']}")
            st.write(f"• {m['note']}")
            st.markdown(f"• **Official:** [{m['url']}]({m['url']})")

    st.markdown("#### Other English tests some programs accept")
    for _, (nm, desc, url) in T.ALT_ENGLISH.items():
        st.markdown(f"- **{nm}** — {desc} · [{url}]({url})")

    st.caption(
        "Only the GRE *Subject* tests have fixed sittings; everything else is "
        "on-demand. Always confirm current dates, fees, and which test a program "
        "accepts on the official sites — these change."
    )


# ============================================================================
# FOOTER
# ============================================================================

st.markdown("---")
st.markdown(
    f"<div style='text-align:center;color:#666;'>"
    f"<p><strong>Global PhD Tracker</strong> · dates recomputed for {TODAY.isoformat()}</p>"
    f"<p>⚠️ Always verify deadlines and requirements on official university websites.</p>"
    f"</div>", unsafe_allow_html=True)
