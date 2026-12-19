"""Render the PostgreSQL cohort fixture for psql on a disposable database."""
from pathlib import Path

root = Path(__file__).resolve().parents[1]
fixture = (root / "tests/cohort_outcomes_fixture.sql").read_text(encoding="utf-8")
report = (root / "growth/cohort-outcomes.sql").read_text(encoding="utf-8")
print(fixture.replace("-- REPORT_VIEW", "CREATE TEMP VIEW cohort_report AS " + report))
