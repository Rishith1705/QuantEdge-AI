"""Open every page in both periods and fail on any error."""
import pytest
from streamlit.testing.v1 import AppTest

from config import ROOT
from dashboard.common import DEVELOPMENT, FINAL
from tests.helpers import random_market

MODULES = ["overview", "signals", "factor_analysis", "backtest", "risk_dashboard", "analytics", "data_explorer", "methodology"]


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
    app.slider[5].set_value(20)
    app.button[0].click().run()
    assert not app.exception and app.session_state["lab"][0].strategy.buy_at == 20
    for slider in app.slider[:5]:
        slider.set_value(0)
    app.button[0].click().run()
    assert "Weights" in app.error[0].value
