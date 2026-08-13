"""Main Streamlit bootstrap: styling, session state, sidebar routing."""

import streamlit as st

from auth import init_session_state, logout, render_login_form, require_auth, touch_session
from logging_config import setup_logging

setup_logging()

st.set_page_config(
    page_title="LeetTracker",
    page_icon="🏆",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
    .stApp {
        background: linear-gradient(135deg, #0f0c29 0%, #1a1a2e 50%, #16213e 100%);
    }
    [data-testid="stSidebar"] {
        background: #1e1e2e;
        border-right: 1px solid #2d3436;
    }
    [data-testid="stSidebar"] .stMarkdown h1 {
        color: #6c5ce7;
        font-size: 1.6rem;
    }
    .kpi-card {
        background: rgba(45, 52, 54, 0.8);
        border: 1px solid #6c5ce7;
        border-radius: 12px;
        padding: 1.2rem;
        text-align: center;
    }
    .kpi-value {
        font-size: 2rem;
        font-weight: 700;
        color: #00cec9;
    }
    .kpi-label {
        font-size: 0.85rem;
        color: #b2bec3;
        text-transform: uppercase;
    }
    .warning-badge {
        background: #fdcb6e;
        color: #2d3436;
        padding: 4px 12px;
        border-radius: 20px;
        font-size: 0.8rem;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.8rem;
    }
    .stButton > button {
        border-radius: 8px;
    }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
init_session_state()

with st.sidebar:
    st.title("🏆 LeetTracker")
    st.caption("Enterprise LeetCode Progress Platform")

    if require_auth():
        st.success(f"👤 {st.session_state.username}")
        st.caption(f"Role: **{st.session_state.role.title()}**")
        if st.button("Logout", use_container_width=True):
            logout()
            st.rerun()
    else:
        render_login_form()

    st.divider()
    st.markdown("### Navigation")
    st.page_link("app.py", label="Home", icon="🏠")
    st.page_link("pages/1_📊_Dashboard.py", label="Dashboard", icon="📊")
    st.page_link("pages/2_🏫_Classes.py", label="Classes", icon="🏫")
    st.page_link("pages/3_🎓_Students.py", label="Students", icon="🎓")
    st.page_link("pages/4_🏆_Leaderboard.py", label="Leaderboard", icon="🏆")
    st.page_link("pages/5_📈_Analytics.py", label="Analytics", icon="📈")
    st.page_link("pages/6_📄_Reports.py", label="Reports", icon="📄")
    st.page_link("pages/7_⚙️_Settings.py", label="Settings", icon="⚙️")

touch_session()

st.title("Welcome to LeetTracker")
st.markdown(
    """
    A scalable platform for tracking, analyzing, and reporting student
    **LeetCode** coding progress across classes and departments.

    Use the sidebar to navigate:
    - **Dashboard** — KPI overview and audit log
    - **Classes** — Manage class partitions
    - **Students** — CRUD, import/export, LeetCode sync
    - **Leaderboard** — Rankings and podium
    - **Analytics** — Statistical insights and charts
    - **Reports** — PDF scorecards and class summaries
    - **Settings** — Backup, restore, cache, demo data
    """
)

if not st.session_state.get("authenticated"):
    st.warning("Please sign in via the sidebar to access protected features.")
else:
    col1, col2, col3 = st.columns(3)
    with col1:
        st.info("📊 View the **Dashboard** for live KPIs")
    with col2:
        st.info("🎓 Manage **Students** and sync LeetCode stats")
    with col3:
        st.info("📄 Generate **Reports** as PDF downloads")
