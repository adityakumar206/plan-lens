import os
import requests
import pandas as pd
from dotenv import load_dotenv

load_dotenv()  # reads the .env file

CIK = "0000855658"  # Lattice Semiconductor
URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
HEADERS = {"User-Agent": os.environ["SEC_USER_AGENT"]}  # stored in .env, not in code

TAGS = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"],
    "gross_profit": ["GrossProfit"],
    "opex": ["OperatingExpenses"],
    "operating_income": ["OperatingIncomeLoss"],
}

def pull_metric(facts, tag_options):
    for tag in tag_options:
        if tag not in facts:
            continue
        df = pd.DataFrame(facts[tag]["units"]["USD"])
        df = df[df["form"].isin(["10-Q", "10-K"])].copy()
        df["start"] = pd.to_datetime(df["start"])
        df["end"] = pd.to_datetime(df["end"])
        df["days"] = (df["end"] - df["start"]).dt.days
        df = df.sort_values("filed")

        # One row per end date, keeping the most recently filed number
        quarters = (df[df["days"].between(80, 100)]
                    .drop_duplicates("end", keep="last")[["end", "val"]])
        years = (df[df["days"].between(350, 380)]
                 .drop_duplicates("end", keep="last"))

        # Q4 = full year minus Q1 to Q3
        q4_rows = []
        for _, yr in years.iterrows():
            inside = quarters[(quarters["end"] > yr["start"]) & (quarters["end"] < yr["end"])]
            already_have = (quarters["end"] == yr["end"]).any()
            if len(inside) == 3 and not already_have:
                q4_rows.append({"end": yr["end"], "val": yr["val"] - inside["val"].sum()})

        quarters = pd.concat([quarters, pd.DataFrame(q4_rows)])
        quarters = quarters.drop_duplicates("end", keep="last").sort_values("end")
        return quarters.set_index("end")["val"]
    return None

def main():
    facts = requests.get(URL, headers=HEADERS, timeout=30).json()["facts"]["us-gaap"]
    data = {name: pull_metric(facts, tags) for name, tags in TAGS.items()}
    df = pd.DataFrame({k: v for k, v in data.items() if v is not None})

    if "opex" not in df:  # fallback if opex isn't reported as one number
        df["opex"] = df["gross_profit"] - df["operating_income"]

    df = df.dropna().tail(12)  # last 3 years of quarters
    df["gross_margin_pct"] = (df["gross_profit"] / df["revenue"] * 100).round(1)

    os.makedirs("data", exist_ok=True)
    df.to_csv("data/lattice_quarterly.csv")
    print(df)

if __name__ == "__main__":
    main()