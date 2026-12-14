"""Exercise the dashboard without external data or credentials."""

from pathlib import Path

import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

from dcf_studio import data


def test_dashboard(monkeypatch):
    overview = data.CompanyOverview("TEST", "Fixture", "Technology", "Software", "", 1e9, 100, 1e9, 1.1, 1e7, 5e7, 1e8)
    revenue = np.array([700, 800, 900, 1000]) * 1e6
    history = pd.DataFrame(
        {
            "Revenue": revenue,
            "Free Cash Flow": 0.12 * revenue,
            "EBITDA": 0.25 * revenue,
            "Operating Income": 0.2 * revenue,
        },
        index=[2021, 2022, 2023, 2024],
    )
    dataset = data.FinancialDataset(overview, data.enrich_historical_ratios(history))
    monkeypatch.setattr(data, "fetch_company_data", lambda ticker: dataset)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45).run()
    assert not app.exception, [e.message for e in app.exception]
    assert not app.error, [e.value for e in app.error]
    assert len(app.get("plotly_chart")) > 0
