"""Classes: manage class partitions."""
import streamlit as st

from auth import can_write, init_session_state, require_auth
from utils import create_class, delete_class, get_all_classes, log_activity, update_class

init_session_state()

st.title("🏫 Classes")
st.caption("Create, update, and delete class partitions")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

readonly = not can_write()
if readonly:
    st.warning("Guest role is read-only.")

df = get_all_classes()
st.subheader(f"All Classes ({len(df)})")
if df.empty:
    st.info("No classes yet. Create one below.")
else:
    st.dataframe(df, use_container_width=True)

if not readonly:
    st.divider()
    st.subheader("Create Class")
    with st.form("create_class"):
        cid = st.text_input("Class ID (e.g. CSE-A)")
        cname = st.text_input("Class Name")
        dept = st.text_input("Department (e.g. CSE)")
        year = st.number_input("Year", min_value=1, max_value=5, value=3)
        sec = st.text_input("Section (e.g. A)")
        if st.form_submit_button("Create"):
            ok, msg = create_class(cid, cname, dept, int(year), sec)
            if ok:
                log_activity(st.session_state.username, st.session_state.role, "create_class", cid)
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

    st.subheader("Delete Class")
    if not df.empty:
        target = st.selectbox("Select class", df["class_id"].tolist())
        purge = st.checkbox("Delete student files too", value=True)
        if st.button("Delete", type="primary"):
            ok, msg = delete_class(target, purge_students=purge)
            if ok:
                log_activity(st.session_state.username, st.session_state.role, "delete_class", target)
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
