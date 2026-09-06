"""Leaderboard: rankings and podium."""
import streamlit as st

from auth import init_session_state, require_auth
from charts import leaderboard_bar
from utils import get_all_classes, get_all_students

init_session_state()

st.title("🏆 Leaderboard")
st.caption("Top performers by solved problems")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

df = get_all_students(include_inactive=False)
if df.empty:
    st.info("No active students yet.")
    st.stop()

classes = get_all_classes()
opts = ["All"] + classes["class_id"].tolist() if not classes.empty else ["All"]
choice = st.selectbox("Class", opts)
metric = st.selectbox("Metric", ["total_solved", "easy_solved", "medium_solved", "hard_solved", "contest_rating"])
top_n = st.slider("Top N", 5, 50, 10)

view = df if choice == "All" else df[df["class_id"] == choice]
if view.empty:
    st.info("No students in this class.")
    st.stop()

st.plotly_chart(leaderboard_bar(view, metric=metric, top_n=top_n), use_container_width=True)

ranked = view.nlargest(top_n, metric).reset_index(drop=True)
medals = ["🥇", "🥈", "🥉"]
rows = []
for i, r in ranked.iterrows():
    medal = medals[i] if i < 3 else f"#{i + 1}"
    rows.append({"Rank": medal, "Name": r["student_name"], "Handle": r["leetcode_username"], metric: r[metric]})
st.dataframe(rows, use_container_width=True)
