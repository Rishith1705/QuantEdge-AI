"""Open every page in both periods and fail on any error."""
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from config import FACTOR_NAMES, ROOT, Settings
from data import data_loader
from data.validator import DataError
from dashboard.common import DEVELOPMENT, FINAL
from engine.strategy import prepare
from tests.helpers import random_market

MODULES = ["overview", "signals", "factor_analysis", "backtest", "risk_dashboard", "analytics", "company", "data_explorer", "methodology"]


def page(module: str, period: str) -> AppTest:
    code = f"from dashboard import {module} as page\nfrom dashboard.common import context\npage.render(context({period!r}))"
    return AppTest.from_string(code, default_timeout=60)


@pytest.mark.parametrize("period", [FINAL, DEVELOPMENT])
@pytest.mark.parametrize("module", MODULES)
def test_page_opens(module, period):
    app = page(module, period).run()
    assert not app.exception and not app.error


def test_whole_app_starts():
    assert not AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run().exception


@pytest.mark.parametrize("module", MODULES)
def test_pages_accept_an_upload(module):
    app = page(module, FINAL)
    app.session_state["upload"] = random_market().to_csv().encode()
    app.session_state["upload_name"] = "mine.csv"
    app.run()
    assert not app.exception and not app.error


def test_lab_runs_and_reports_bad_weights():
    app = page("backtest", FINAL).run()
    sliders = {s.label: s for s in app.slider}
    sliders["Buy at or above"].set_value(20)
    app.button[0].click().run()
    assert not app.exception and app.session_state["lab"][0].strategy.buy_at == 20
    for slider in (s for s in app.slider if s.label in FACTOR_NAMES.values()):
        slider.set_value(0)
    app.button[0].click().run()
    assert "Weights" in app.error[0].value


def lookup(question: str, monkeypatch, matches, module="company", key="company_search") -> AppTest:
    """The page with a made-up market instead of the internet."""
    monkeypatch.setattr(data_loader, "company_list", lambda: matches)
    monkeypatch.setattr(data_loader, "find_companies", lambda _question: {})
    st.cache_data.clear()
    monkeypatch.setattr(data_loader, "download", lambda symbol: random_market())
    app = page(module, FINAL)
    app.session_state[key] = question
    return app.run()


def test_company_lookup_shows_history_and_a_warning(monkeypatch):
    app = lookup("is LIMITED good?", monkeypatch, {"ONE.NS": "One Limited", "TWO.NS": "Two Limited"})
    assert not app.exception
    assert app.header[0].value == "One Limited"
    assert "cannot tell you" in app.warning[0].value
    assert app.selectbox[1].options == ["ONE · One Limited", "TWO · Two Limited"]


def test_company_lookup_asks_when_many_match(monkeypatch):
    app = lookup("h", monkeypatch, {f"H{i}.NS": f"Company {i}" for i in range(9)})
    assert not app.exception and not app.header and app.selectbox[1].value is None


def test_factor_analysis_of_a_company(monkeypatch):
    app = lookup("ONE · One Limited", monkeypatch, {"ONE.NS": "One Limited"}, "factor_analysis", "factor_company")
    assert not app.exception and app.header[0].value == "One Limited"
    scores = prepare(random_market(), Settings().strategy).decisions[-1].factors
    assert all(f"## {value:+.0f}" in [m.value for m in app.markdown] for value in scores.values())


def test_factor_analysis_waits_for_a_choice(monkeypatch):
    app = lookup("h", monkeypatch, {f"H{i}.NS": f"Company {i}" for i in range(9)}, "factor_analysis", "factor_company")
    assert not app.exception and not app.header and app.selectbox[1].value is None


def test_company_lookup_picks_a_suggestion(monkeypatch):
    app = lookup("TWO · Two Limited", monkeypatch, {"ONE.NS": "One Limited", "TWO.NS": "Two Limited"})
    assert not app.exception and app.header[0].value == "Two Limited" and len(app.selectbox) == 1


def test_company_lookup_explains_a_short_history(monkeypatch):
    monkeypatch.setattr(data_loader, "load_company", lambda *_: (_ for _ in ()).throw(DataError("Only 3 usable days.")))
    app = lookup("ONE · One Limited", monkeypatch, {"ONE.NS": "One Limited"})
    assert not app.exception and "too little history" in app.warning[0].value


def test_company_lookup_with_no_match(monkeypatch):
    app = lookup("Nothing Matches This", monkeypatch, {})
    assert not app.exception and "No NSE company matched" in app.warning[0].value
