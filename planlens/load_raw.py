"""Loads Lattice's SEC facts into Snowflake RAW.SEC_FACTS, exactly as received."""
import os
from datetime import datetime, timezone

import pandas as pd
import requests
from dotenv import load_dotenv
from snowflake.connector.pandas_tools import write_pandas

try:
    from planlens.snowflake_conn import connect
except ImportError:
    from snowflake_conn import connect

load_dotenv()

CIK = "0000855658"  # Lattice Semiconductor
URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
TAGS = [
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "GrossProfit",
    "OperatingExpenses",
    "OperatingIncomeLoss",
]


def fetch_raw_facts():
    """Download every USD fact for our tags, without cleaning anything."""
    headers = {"User-Agent": os.environ["SEC_USER_AGENT"]}
    facts = requests.get(URL, headers=headers, timeout=30).json()["facts"]["us-gaap"]
    loaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    rows = []
    for tag in TAGS:
        if tag not in facts:
            continue
        for r in facts[tag]["units"].get("USD", []):
            rows.append({
                "CIK": CIK,
                "TAG": tag,
                "PERIOD_START": r.get("start"),
                "PERIOD_END": r.get("end"),
                "VAL": r.get("val"),
                "FORM": r.get("form"),
                "FISCAL_YEAR": r.get("fy"),
                "FISCAL_PERIOD": r.get("fp"),
                "FILED": r.get("filed"),
                "ACCESSION": r.get("accn"),
                "LOADED_AT": loaded_at,
            })
    return pd.DataFrame(rows)


def main():
    df = fetch_raw_facts()
    print(f"Downloaded {len(df)} raw facts from the SEC")

    with connect() as conn:
        success, _, nrows, _ = write_pandas(
            conn, df, table_name="SEC_FACTS", schema="RAW",
            auto_create_table=True, overwrite=True,
        )
        print(f"Loaded {nrows} rows into PLANLENS.RAW.SEC_FACTS (success={success})")

        cur = conn.cursor()
        cur.execute("SELECT TAG, COUNT(*) FROM PLANLENS.RAW.SEC_FACTS GROUP BY TAG ORDER BY TAG")
        for tag, count in cur.fetchall():
            print(f"  {tag}: {count} rows")


if __name__ == "__main__":
    main()