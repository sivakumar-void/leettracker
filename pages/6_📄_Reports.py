"""Reports: PDF scorecards and class summaries."""
from pathlib import Path

import streamlit as st

from auth import init_session_state, require_auth
from config import PDF_DIR
from pdf_export import generate_class_report, generate_student_scorecard
from utils import get_all_classes, get_class, get_student_by_id, get_students_by_class, log_activity

init_session_state()

st.title("📄 Reports")
st.caption("Downloadable PDF scorecards and summaries")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

classes = get_all_classes()
if classes.empty:
    st.info("No classes yet.")
    st.stop()

cid = st.selectbox("Class", classes["class_id"].tolist())
info = get_class(cid)
students = get_students_by_class(cid)

tab1, tab2 = st.tabs(["Student Scorecard", "Class Summary"])

with tab1:
    if students.empty:
        st.info("No students in this class.")
    else:
        labels = {f"{r['roll_number']} — {r['student_name']}": r["student_id"] for _, r in students.iterrows()}
        pick = st.selectbox("Student", list(labels.keys()))
        if st.button("Generate Scorecard"):
            rec = get_student_by_id(labels[pick])
            if rec:
                pdf = generate_student_scorecard(rec)
                log_activity(st.session_state.username, st.session_state.role, "pdf_scorecard", pick)
                st.download_button("⬇️ Download PDF", pdf, file_name=f"scorecard_{rec['roll_number']}.pdf", mime="application/pdf")

with tab2:
    if st.button("Generate Class Report"):
        pdf = generate_class_report(info or {"class_id": cid}, students)
        out = PDF_DIR / f"class_{cid}.pdf"
        out.write_bytes(pdf)
        log_activity(st.session_state.username, st.session_state.role, "pdf_class", cid)
        st.download_button("⬇️ Download PDF", pdf, file_name=f"class_{cid}.pdf", mime="application/pdf")
        st.success(f"Saved to {out}")
