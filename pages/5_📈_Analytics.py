"""Analytics: statistical insights and charts."""
import streamlit as st

from auth import init_session_state, require_auth
from charts import (
    class_comparison_bar,
    compute_statistics,
    difficulty_donut,
    percentile_box_plot,
    solved_vs_rating_scatter,
)
from utils import get_all_students

init_session_state()

st.title("📈 Analytics")
st.caption("Distributions, comparisons, and percentiles")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

df = get_all_students(include_inactive=False)
if df.empty:
    st.info("No active students yet.")
    st.stop()

stats = compute_statistics(df)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Count", stats["count"])
c2.metric("Mean Solved", stats["mean"])
c3.metric("Median", stats["median"])
c4.metric("P90", stats["p90"])

st.divider()
col1, col2 = st.columns(2)
with col1:
    st.plotly_chart(
        difficulty_donut(int(df["easy_solved"].sum()), int(df["medium_solved"].sum()), int(df["hard_solved"].sum())),
        use_container_width=True,
    )
with col2:
    st.plotly_chart(class_comparison_bar(df), use_container_width=True)

st.plotly_chart(solved_vs_rating_scatter(df), use_container_width=True)
st.plotly_chart(percentile_box_plot(df), use_container_width=True)

with st.expander("Raw statistics"):
    st.json(stats)
