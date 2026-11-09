"""Starter UI for validating the shared JSON; full preferences form is next."""
import json
from pathlib import Path
import streamlit as st
from pydantic import ValidationError
from agent.orchestrator import plan

st.title("Travel Planning AI Agent")
st.info("Foundation prototype: validates shared input. Live recommendations and scheduling are not implemented yet.")
raw = st.text_area("Shared preferences JSON", Path(__file__).with_name("shared").joinpath("sample_input.json").read_text(), height=400)
if st.button("Validate and run module scaffolds"):
    try:
        st.json(plan(json.loads(raw)))
    except (ValueError, ValidationError, KeyError) as error:
        st.error(str(error))
