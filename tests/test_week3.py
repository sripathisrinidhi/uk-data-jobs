import json
from decimal import Decimal
from pathlib import Path

from jobsintel.insights import build_insights

DATA = json.loads((Path(__file__).parent / "fixtures_insights.json").read_text())


def test_insights_report_has_findings_and_tables():
    md = build_insights(DATA)
    assert md.startswith("# What 401 UK data job adverts say")
    assert "removed as paid training-course ads" in md
    assert "## Top 20 skills" in md and "| SQL |" in md
    assert "Most requested skills: **SQL**" in md


def test_insights_handles_decimals_and_missing_salaries():
    d = {"counts": [{"jobs_total": 10, "jobs_clean": 9, "jobs_analysed": 5, "jobs_with_salary": 0, "since": "2026-11-15"}],
         "skills": [{"skill": "Python", "n_jobs": 5, "pct_of_jobs": Decimal("100.0"), "median_salary": None}],
         "roles": [{"role_family": "data_analyst", "n_jobs": 5, "median_salary": None, "pct_visa_yes": Decimal("0"),
                    "pct_remote": Decimal("0"), "pct_hybrid": Decimal("20.0")}],
         "locations": [], "premium": [], "london": []}
    md = build_insights(d)
    assert "| Python | 5 | 100.0 | n/a |" in md
