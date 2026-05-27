"""
melodicpulse.py -- Pulse Ark MelodicPulse Streamlit App
Run: streamlit run melodicpulse.py
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
from agent import PlaylistCuratorAgent
from music_db import load_session_memory

st.set_page_config(
    page_title="Pulse Ark -- MelodicPulse",
    page_icon="🎵",
    layout="wide",
)

st.markdown("""
<style>
.track-card {
    background: #1a1a2e;
    border-left: 4px solid #6c63ff;
    padding: 12px 16px;
    border-radius: 6px;
    margin-bottom: 4px;
}
.suggestion-card {
    background: #1a2e1a;
    border-left: 4px solid #27ae60;
    padding: 12px 16px;
    border-radius: 6px;
    margin-bottom: 4px;
}
.tag-pill {
    background: #2d2d44;
    color: #a89fff;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.75rem;
    margin-right: 4px;
}
.suggest-pill {
    background: #1e3d1e;
    color: #7dcea0;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 0.75rem;
    margin-right: 4px;
}
</style>
""", unsafe_allow_html=True)

col_logo, col_title = st.columns([1, 8])
with col_logo:
    st.markdown("## 🎵")
with col_title:
    st.markdown("## Pulse Ark — MelodicPulse")
    st.caption("Music for Every Heartbeat · AI-powered therapeutic session planner")

st.divider()

st.subheader("① Patient / Subject Profile")

col1, col2 = st.columns(2)

with col1:
    subject_type = st.selectbox(
        "Subject Type",
        ["Senior", "Animal", "Special Needs Child", "Adult"],
        help="Select the therapy subject",
    )
    subject_age = st.number_input("Age", min_value=1, max_value=120, value=75)
    condition = st.text_input(
        "Primary Condition / State",
        placeholder="e.g. Mid-stage dementia, separation anxiety, ADHD, depression, post-surgery recovery",
    )

with col2:
    goal = st.selectbox(
        "Session Goal",
        [
            "Anxiety Relief",
            "Memory Stimulation",
            "Sleep Induction",
            "Focus Enhancement",
            "Mood Uplift / Energy",
            "Pain Management Aid",
        ],
    )
    duration_min = st.slider("Session Duration (min)", min_value=10, max_value=60, value=30, step=5)
    notes = st.text_area(
        "Additional Notes (optional)",
        placeholder="e.g. Dislikes string instruments, prefers faster tempos, 3rd weekly visit",
        height=80,
    )

st.divider()

run_col, _ = st.columns([2, 6])
with run_col:
    run_button = st.button("🎼 Generate Session Plan", type="primary", use_container_width=True)

if run_button:
    if not condition:
        st.warning("Please enter the primary condition / state.")
        st.stop()

    profile = {
        "subject_type": subject_type,
        "subject_age": subject_age,
        "condition": condition,
        "goal": goal,
        "duration_min": duration_min,
        "notes": notes or "None",
    }

    with st.status("🤖 MelodicPulse Agent is thinking...", expanded=True) as status:
        try:
            agent = PlaylistCuratorAgent()

            def on_step(icon, message):
                st.write(f"{icon} {message}")

            plan = agent.run(profile, step_callback=on_step)
            status.update(label="✅ Session plan ready!", state="complete", expanded=False)
        except ValueError as e:
            status.update(label="❌ Configuration error", state="error")
            st.error(f"Configuration error: {e}")
            st.info("Please set `GROQ_API_KEY` in your `.env` file.")
            st.stop()
        except Exception as e:
            status.update(label="❌ Agent error", state="error")
            st.error(f"Agent error: {e}")
            st.stop()

    if "error" in plan:
        st.error(f"Response parse error: {plan['error']}")
        with st.expander("View raw LLM response"):
            st.code(plan.get("raw", ""))
        st.stop()

    st.subheader("② Generated Session Plan")

    db_count = len(plan["tracks"])
    extra_count = len(plan.get("additional_suggestions", []))
    total_tracks = db_count + extra_count

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Tracks", f"{total_tracks} ({db_count} DB + {extra_count} AI)")
    m2.metric("Total Duration", f"{plan['total_duration_min']} min")
    m3.metric("Session Goal", goal)
    m4.metric("Subject", f"{subject_type} · Age {subject_age}")

    st.divider()

    col_reason, col_flow = st.columns(2)
    with col_reason:
        st.markdown("**🧠 Clinical Rationale**")
        st.info(plan.get("reasoning", ""))
        st.markdown("**⚡ Tempo Arc (Entrainment)**")
        st.info(plan.get("tempo_strategy", ""))
    with col_flow:
        st.markdown("**🌊 Session Flow (ISO Principle)**")
        st.info(plan.get("session_flow", ""))
        caution = plan.get("cautions", "None")
        if caution and caution.lower() not in ("none", "n/a", ""):
            st.markdown("**⚠️ Cautions**")
            st.warning(caution)

    st.divider()

    # ── Section A: DB Catalogue Tracks ────────────────────────────
    st.markdown("**💿 Catalogue Tracks** — ready to play")
    if plan["tracks"]:
        for i, track in enumerate(plan["tracks"], 1):
            tags_html = " ".join([f'<span class="tag-pill">{t}</span>' for t in track["tags"]])
            st.markdown(f"""
<div class="track-card">
<b>{i}. {track['title']}</b> &nbsp; <span style="color:#8b8b9a">{track['composer']}</span><br>
🎵 {track['key']} &nbsp;|&nbsp; ♩ {track['bpm']} BPM &nbsp;|&nbsp; ⏱ {track['duration_min']} min<br>
{tags_html}
</div>
""", unsafe_allow_html=True)
            youtube_url = track.get("youtube_url")
            if youtube_url:
                st.link_button("▶️ Listen on YouTube", youtube_url, use_container_width=False)
    else:
        st.caption("No catalogue tracks selected for this session.")

    # ── Section B: LLM Additional Suggestions ─────────────────────
    additional = plan.get("additional_suggestions", [])
    if additional:
        st.divider()
        st.markdown("**💡 AI Additional Suggestions** — recommended beyond the catalogue")
        st.caption("These pieces are not in the local database. The AI recommends them based on clinical knowledge.")
        for j, s in enumerate(additional, 1):
            yt_search = f"https://www.youtube.com/results?search_query={s.get('youtube_search','').replace(' ','+')}"
            st.markdown(f"""
<div class="suggestion-card">
<b>{j}. {s.get('title','Unknown')}</b> &nbsp; <span style="color:#7dcea0">{s.get('composer','')}</span>
<span class="suggest-pill">AI suggestion</span><br>
🎵 {s.get('key','—')} &nbsp;|&nbsp; ♩ {s.get('bpm','—')} BPM &nbsp;|&nbsp; ⏱ {s.get('duration_min','—')} min<br>
<span style="color:#aed6a0; font-size:0.85rem;">{s.get('reason','')}</span>
</div>
""", unsafe_allow_html=True)
            st.link_button("🔍 Search on YouTube", yt_search, use_container_width=False)

    st.divider()
    st.subheader("③ Save Session Result (Learn)")

    fb_col1, fb_col2 = st.columns([3, 2])
    with fb_col1:
        feedback = st.slider(
            "Session Satisfaction Rating (Volunteer / Therapist)",
            min_value=1, max_value=5, value=4,
            help="This score is used to improve future AI recommendations",
        )
    with fb_col2:
        if st.button("💾 Save & Learn", use_container_width=True):
            agent.learn(plan, feedback_score=feedback)
            st.success("✅ Session saved! Will be reflected in the next session.")

with st.expander("📚 Past Session History"):
    memory = load_session_memory()
    if not memory:
        st.info("No sessions saved yet. Create a session plan and save it.")
    else:
        import pandas as pd
        df = pd.DataFrame(memory)
        display_cols = ["date", "subject_type", "subject_age", "goal", "feedback_score"]
        available = [c for c in display_cols if c in df.columns]
        st.dataframe(df[available], use_container_width=True)

st.markdown("---")
st.caption("Pulse Ark · Music for Every Heartbeat · UK Charity · pulseark.org")
