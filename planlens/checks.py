import sys
import pandas as pd

TOLERANCE = 1_000  # allow $1K rounding difference


def fmt(dates):
    """Turn a list of timestamps into readable strings like '2024-06-29'."""
    return [str(d.date()) for d in dates]


def run_checks(df):
    results = []

    def add(check, status, detail):
        results.append({"check": check, "status": status, "detail": detail})

    # 1. No missing values
    missing = int(df.isna().sum().sum())
    add("No missing values", "PASS" if missing == 0 else "FAIL",
        f"{missing} missing cells")

    # 2. One row per quarter
    dups = int(df.index.duplicated().sum())
    add("One row per quarter", "PASS" if dups == 0 else "FAIL",
        f"{dups} duplicate dates")

    # 3. No skipped quarters (13 weeks = 91 days, 14 weeks = 98 days)
    gaps = df.index.to_series().diff().dt.days.dropna()
    bad_gaps = gaps[~gaps.between(84, 98)]
    add("No skipped quarters", "PASS" if bad_gaps.empty else "FAIL",
        "all quarters 13 or 14 weeks apart" if bad_gaps.empty
        else f"unusual gaps at {fmt(bad_gaps.index)}")

    # 4. Gross profit - opex = operating income
    diff = (df["gross_profit"] - df["opex"] - df["operating_income"]).abs()
    bad = diff[diff > TOLERANCE]
    add("Gross profit - opex = operating income", "PASS" if bad.empty else "FAIL",
        "holds for every quarter" if bad.empty
        else f"mismatch at {fmt(bad.index)}")

    # 5. 14-week quarters
    for d in gaps[gaps == 98].index:
        add("14-week quarter", "WARN",
            f"{d.date()} has 14 weeks (53-week fiscal year), so it is not fully comparable")

    # 6. Gross margin far from normal (more than 3 points from the median)
    median = df["gross_margin_pct"].median()
    for d, gm in df["gross_margin_pct"].items():
        if abs(gm - median) > 3:
            add("Unusual gross margin", "WARN",
                f"{d.date()} margin {gm}% vs typical {median:.1f}%")

    # 7. Big revenue jump (more than 25% quarter over quarter)
    qoq = df["revenue"].pct_change() * 100
    for d, change in qoq.items():
        if pd.notna(change) and abs(change) > 25:
            add("Big revenue change", "WARN",
                f"{d.date()} revenue changed {change:+.1f}% vs prior quarter")

    # 8. Same value in two quarters (possible copy error)
    for col in ["revenue", "gross_profit", "opex", "operating_income"]:
        repeated = df[col][df[col].duplicated(keep=False)]
        for value in repeated.unique():
            dates = fmt(repeated[repeated == value].index)
            add("Repeated value", "WARN",
                f"{col} of {value:,.0f} appears in {dates}, verify against filings")

    return pd.DataFrame(results)


def main():
    df = pd.read_csv("data/lattice_quarterly.csv", index_col="end", parse_dates=True)
    report = run_checks(df)

    pd.set_option("display.max_colwidth", None)
    pd.set_option("display.width", 200)
    print(report.to_string(index=False))
    report.to_csv("data/check_report.csv", index=False)

    if (report["status"] == "FAIL").any():
        print("\nData checks FAILED. Fix the data before modeling.")
        sys.exit(1)
    print("\nAll FAIL checks passed. Review the warnings above.")


if __name__ == "__main__":
    main()