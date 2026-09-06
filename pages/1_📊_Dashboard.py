"""Dashboard: KPI overview and audit log."""
import streamlit as st

from auth import init_session_state, require_auth
from utils import get_activity_logs, get_all_classes, get_all_students, log_activity

init_session_state()

st.title("📊 Dashboard")
st.caption("Live KPIs across all classes")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

df = get_all_students(include_inactive=False)
classes = get_all_classes()

total = len(df)
avg_solved = round(df["total_solved"].mean(), 1) if not df.empty else 0
total_solves = int(df["total_solved"].sum()) if not df.empty else 0
class_count = len(classes)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Active Students", total)
c2.metric("Classes", class_count)
c3.metric("Avg Solved", avg_solved)
c4.metric("Total Solves", total_solves)

log_activity(st.session_state.username, st.session_state.role, "view_dashboard", f"students={total}")

st.divider()
st.subheader("Recent Activity")
logs = get_activity_logs(limit=50)
if logs.empty:
    st.info("No activity yet.")
else:
    st.dataframe(logs, use_container_width=True)
