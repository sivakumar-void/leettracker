"""Students: CRUD, import/export, LeetCode sync."""
import io

import pandas as pd
import streamlit as st

from auth import can_write, init_session_state, require_auth
from extract import batch_sync_students, sync_student
from utils import (
    create_student,
    get_all_classes,
    get_students_by_class,
    import_students_from_df,
    log_activity,
    purge_student,
    restore_student,
    soft_delete_student,
    update_student,
    validate_upload,
)

init_session_state()

st.title("🎓 Students")
st.caption("CRUD, bulk import/export, and LeetCode sync")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

readonly = not can_write()
classes = get_all_classes()
if classes.empty:
    st.info("No classes yet. Create one in the Classes page first.")
    st.stop()

class_ids = classes["class_id"].tolist()
cid = st.selectbox("Class", class_ids)
students = get_students_by_class(cid)

st.subheader(f"Students in {cid} ({len(students)})")
st.dataframe(students, use_container_width=True)

# Export
if not students.empty:
    csv_bytes = students.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Export CSV", csv_bytes, file_name=f"{cid}.csv", mime="text/csv")

if readonly:
    st.warning("Guest role is read-only.")
    st.stop()

st.divider()
st.subheader("Add Student")
with st.form("add_student"):
    roll = st.text_input("Roll Number")
    name = st.text_input("Student Name")
    dept = st.text_input("Department", value="CSE")
    year = st.number_input("Year", min_value=1, max_value=5, value=3)
    sec = st.text_input("Section", value="A")
    lc = st.text_input("LeetCode Username")
    if st.form_submit_button("Add"):
        ok, msg, _sid = create_student(roll, name, dept, int(year), sec, cid, lc)
        if ok:
            log_activity(st.session_state.username, st.session_state.role, "create_student", f"{cid}/{roll}")
            st.success(msg)
            st.rerun()
        else:
            st.error(msg)

st.divider()
st.subheader("Import (XLSX/CSV)")
up = st.file_uploader("Upload file", type=["xlsx", "csv"])
if up is not None:
    ok, msg = validate_upload(up.size, up.name)
    if not ok:
        st.error(msg)
    elif st.button("Run Import"):
        try:
            if up.name.lower().endswith(".csv"):
                idf = pd.read_csv(up)
            else:
                idf = pd.read_excel(up, engine="openpyxl")
            count, errors = import_students_from_df(cid, idf)
            log_activity(st.session_state.username, st.session_state.role, "import_students", f"{cid}:{count}")
            st.success(f"Imported {count} students.")
            for e in errors[:20]:
                st.warning(e)
            st.rerun()
        except (ValueError, OSError) as exc:
            st.error(f"Import failed: {exc}")

st.divider()
st.subheader("LeetCode Sync")
if students.empty:
    st.info("No students to sync.")
else:
    active = students[students["status"] == "Active"]
    col1, col2 = st.columns(2)
    with col1:
        single = st.selectbox("Single sync", active["leetcode_username"].tolist() if not active.empty else [])
        if st.button("Sync Selected"):
            row = active[active["leetcode_username"] == single].iloc[0].to_dict()
            with st.spinner(f"Syncing {single}..."):
                res = sync_student(row["class_id"], row["student_id"], single, local_data=row)
            if res.success and not res.offline_mode:
                st.success(f"{single}: {res.data.get('total_solved', 0)} solved")
                log_activity(st.session_state.username, st.session_state.role, "sync_student", single)
                st.rerun()
            else:
                st.error(res.error or "Sync failed")
    with col2:
        if st.button("Sync All in Class"):
            recs = active.to_dict(orient="records")
            prog = st.progress(0)
            status = st.empty()

            def _cb(done: int, total: int, msg: str) -> None:
                prog.progress(done / total if total else 1.0)
                status.text(msg)

            report = batch_sync_students(recs, progress_callback=_cb)
            log_activity(st.session_state.username, st.session_state.role, "batch_sync", f"{cid}:{len(report.successful)} ok")
            st.success(f"Done: {len(report.successful)} ok, {len(report.invalid)} invalid, {len(report.failed)} failed")

st.divider()
st.subheader("Manage Status")
if not students.empty:
    sid_map = {f"{r['roll_number']} — {r['student_name']}": r["student_id"] for _, r in students.iterrows()}
    pick = st.selectbox("Select student", list(sid_map.keys()))
    sid = sid_map[pick]
    c1, c2, c3 = st.columns(3)
    if c1.button("Deactivate"):
        ok, msg = soft_delete_student(cid, sid)
        st.success(msg) if ok else st.error(msg)
        if ok:
            st.rerun()
    if c2.button("Reactivate"):
        ok, msg = restore_student(cid, sid)
        st.success(msg) if ok else st.error(msg)
        if ok:
            st.rerun()
    if c3.button("Purge Forever", type="primary"):
        ok, msg = purge_student(cid, sid)
        st.success(msg) if ok else st.error(msg)
        if ok:
            st.rerun()
