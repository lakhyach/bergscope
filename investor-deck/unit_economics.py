"""Editable scenario model. No actuals are imputed."""
import argparse
import csv
import sys
from contextlib import nullcontext

SCENARIOS = [
    ("Conservative", 999, 180, 350, 125, 8000, 0.04),
    ("Base", 999, 90, 200, 90, 4800, 0.025),
    ("Upside", 1299, 120, 190, 100, 3500, 0.018),
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", help="Write scenario output to a CSV file")
    args = parser.parse_args()
    with (open(args.csv, "w", newline="", encoding="utf-8") if args.csv else nullcontext(sys.stdout)) as stream:
        writer = csv.writer(stream)
        writer.writerow(["Scenario", "Monthly ARPA", "Infrastructure", "Direct support", "Payment/vendor cost",
                         "CAC", "Monthly logo churn", "Gross margin", "CAC payback months", "Gross profit LTV",
                         "LTV/CAC", "Evidence status"])
        for name, arpa, infra, support, vendor, cac, churn in SCENARIOS:
            gross = arpa - infra - support - vendor
            ltv = gross / churn
            writer.writerow([name, arpa, infra, support, vendor, cac, churn, round(gross / arpa, 4),
                             round(cac / gross, 2), round(ltv, 2), round(ltv / cac, 2), "Assumption"])
        writer.writerow(["Actuals", "", "", "", "", "", "", "", "", "", "", "Unavailable; pre-revenue"])


if __name__ == "__main__":
    main()
