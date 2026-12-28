"""Your own frontend.py, unchanged, behind a login. Run: streamlit run prod/ui.py"""
import runpy
import sys
import streamlit as st

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from fastapi import HTTPException
from prod.auth import current_user
from prod.settings import ROOT

if "user" not in st.session_state:
    token = st.text_input("Your login token", type="password")
    if token:
        try:
            st.session_state.user = current_user(f"Bearer {token}")
            st.rerun()
        except HTTPException:
            st.error("Wrong token")
    st.stop()

from prod.features import install

install()
runpy.run_path(str(ROOT / "frontend.py"), run_name="__main__")
