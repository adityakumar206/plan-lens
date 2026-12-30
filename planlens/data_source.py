"""Where the quarterly data comes from: the dbt table in Snowflake, or the CSV snapshot.

Set PLANLENS_DATA_SOURCE=snowflake in .env to use Snowflake. If Snowflake can't be
reached, it falls back to the CSV snapshot so the app keeps working.
"""
import os
from functools import lru_cache

import pandas as pd
from dotenv import load_dotenv

load_dotenv()

CSV_PATH = "data/lattice_quarterly.csv"
TABLE = "PLANLENS.ANALYTICS.FCT_QUARTERLY_FINANCIALS"
COLUMNS = ["revenue", "gross_profit", "opex", "operating_income", "gross_margin_pct"]


def _from_csv():
    return pd.read_csv(CSV_PATH, index_col="end", parse_dates=True)[COLUMNS]


def _from_snowflake():
    try:
        from planlens.snowflake_conn import connect
    except ImportError:
        from snowflake_conn import connect

    with connect() as conn:
        cur = conn.cursor()
        cur.execute(f"""
            SELECT QUARTER_END, REVENUE, GROSS_PROFIT, OPEX, OPERATING_INCOME, GROSS_MARGIN_PCT
            FROM {TABLE} ORDER BY QUARTER_END
        """)
        rows = cur.fetchall()

    df = pd.DataFrame(rows, columns=["end"] + COLUMNS)
    df["end"] = pd.to_datetime(df["end"])
    df[COLUMNS] = df[COLUMNS].astype(float)  # Snowflake returns exact decimals
    return df.set_index("end")


@lru_cache(maxsize=1)
def _load():
    """Load once per run, so the app doesn't query Snowflake on every click."""
    if os.getenv("PLANLENS_DATA_SOURCE", "csv").lower() == "snowflake":
        try:
            return _from_snowflake(), "snowflake"
        except Exception as e:
            print(f"Snowflake unavailable ({e}). Using the CSV snapshot instead.")
    return _from_csv(), "csv"


def load_quarterly():
    """The quarterly table, indexed by quarter end date."""
    df, _ = _load()
    return df.copy()


def current_source():
    """'snowflake' or 'csv', whichever was actually used."""
    return _load()[1]


def export_snapshot():
    """Save the Snowflake table to the CSV, so the backup has the latest data."""
    df = _from_snowflake()
    df.to_csv(CSV_PATH)
    return len(df)


def reconcile():
    """Compare Snowflake (dbt) against the CSV (Python pipeline), quarter by quarter."""
    sf, csv = _from_snowflake(), _from_csv()
    print(f"Snowflake quarters: {len(sf)}   CSV quarters: {len(csv)}")

    if not sf.index.equals(csv.index):
        print("Quarter dates differ:")
        print("  Only in Snowflake:", [str(d.date()) for d in sf.index.difference(csv.index)])
        print("  Only in CSV:      ", [str(d.date()) for d in csv.index.difference(sf.index)])
        return False

    diff = (sf - csv).abs()
    worst = diff.max()
    print("Largest difference per column:")
    print(worst.to_string())

    money_ok = (worst[["revenue", "gross_profit", "opex", "operating_income"]] < 1).all()
    margin_ok = worst["gross_margin_pct"] < 0.05
    if money_ok and margin_ok:
        print(f"\nAll {len(sf)} quarters match between Snowflake (dbt) and the CSV (Python).")
        return True
    print("\nMismatch found. See the differences above.")
    return False


if __name__ == "__main__":
    reconcile()