"""Methodology and AI log, read from the same files that ship in docs/."""
from __future__ import annotations

import streamlit as st

from config import ROOT
from dashboard.common import Context


def render(ctx: Context) -> None:
    st.title("Methodology and AI log")
    tabs = st.tabs(["Method and formulas", "Limits and what we left out", "AI log"])
    for tab, name in zip(tabs, ("METHODOLOGY.md", "LIMITS.md", "AI_LOG.md")):
        text = (ROOT / "docs" / name).read_text(encoding="utf-8")
        tab.markdown(text.split("\n", 1)[1])        # the tab already carries the title
