"""Settings: backup, restore, cache, demo data."""
import streamlit as st

from auth import can_backup, hash_password, init_session_state, require_auth
from config import BACKUP_RETENTION_COUNT
from extract import clear_api_cache
from utils import create_backup, generate_demo_data, list_backups, log_activity, restore_backup

init_session_state()

st.title("⚙️ Settings")
st.caption("Backup, restore, cache, and demo data")

if not require_auth():
    st.warning("Please sign in via the sidebar on the Home page.")
    st.stop()

tab1, tab2, tab3 = st.tabs(["Backup & Restore", "Cache", "Demo & Credentials"])

with tab1:
    if not can_backup():
        st.warning("Backup requires admin/faculty role.")
    else:
        label = st.text_input("Backup label (optional)")
        if st.button("Create Backup"):
            ok, msg, _path = create_backup(label.strip())
            if ok:
                log_activity(st.session_state.username, st.session_state.role, "backup", label)
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)
        st.divider()
        st.subheader(f"Backups (keep last {BACKUP_RETENTION_COUNT})")
        backups = list_backups()
        if not backups:
            st.info("No backups yet.")
        else:
            for b in backups:
                c1, c2 = st.columns([3, 1])
                c1.write(f"**{b['filename']}** — {b['size_mb']} MB — {b['created']} — {b['file_count']} files")
                if c2.button("Restore", key=b["filename"]):
                    ok, msg = restore_backup(b["path"])
                    if ok:
                        log_activity(st.session_state.username, st.session_state.role, "restore", b["filename"])
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

with tab2:
    st.write("Clear cached LeetCode API responses.")
    if st.button("Clear API Cache"):
        clear_api_cache()
        st.success("Cache cleared.")

with tab3:
    if not can_backup():
        st.warning("Demo data requires admin/faculty role.")
    else:
        if st.button("Generate Demo Data"):
            ok, msg = generate_demo_data()
            st.success(msg) if ok else st.error(msg)
    st.divider()
    st.subheader("Generate Password Hash")
    pw = st.text_input("Password", type="password")
    if st.button("Hash"):
        if pw:
            st.code(hash_password(pw))
        else:
            st.warning("Enter a password first.")
