import pandas as pd
from dataclasses import dataclass, asdict

try:
    from planlens.data_source import load_quarterly
except ImportError:
    from data_source import load_quarterly

# Show every column in the terminal instead of hiding some with "..."
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 200)


@dataclass
class Drivers:
    demand_change_pct: float = 0.0     # change in units sold
    price_change_pct: float = 0.0      # change in average selling price
    unit_cost_change_pct: float = 0.0  # change in cost to make each unit
    opex_change_pct: float = 0.0       # change in operating expenses


# Preset scenarios (all numbers are % changes vs the baseline quarter)
SCENARIOS = {
    "base": Drivers(),
    "upside": Drivers(demand_change_pct=10, price_change_pct=3, opex_change_pct=5),
    "downside": Drivers(demand_change_pct=-15, price_change_pct=-2, unit_cost_change_pct=3),
}

# Written-out formulas, so every number can be explained and audited
FORMULAS = {
    "revenue": "baseline revenue x (1 + demand %) x (1 + price %)",
    "cogs": "baseline cost of goods x (1 + demand %) x (1 + unit cost %)",
    "gross_profit": "revenue - cost of goods",
    "opex": "baseline opex x (1 + opex %)",
    "operating_income": "gross profit - opex",
}


def load_baseline(quarter=None):
    """Return the starting numbers. Defaults to the latest quarter."""
    df = load_quarterly()
    row = df.iloc[-1] if quarter is None else df.loc[pd.Timestamp(quarter)]
    return {
        "quarter": str(row.name.date()),
        "revenue": float(row["revenue"]),
        "cogs": float(row["revenue"] - row["gross_profit"]),
        "opex": float(row["opex"]),
        "operating_income": float(row["operating_income"]),
    }


def run_scenario(base, d):
    """Apply the drivers to the baseline and return the new results."""
    volume = 1 + d.demand_change_pct / 100
    price = 1 + d.price_change_pct / 100
    unit_cost = 1 + d.unit_cost_change_pct / 100

    revenue = base["revenue"] * volume * price
    cogs = base["cogs"] * volume * unit_cost
    gross_profit = revenue - cogs
    opex = base["opex"] * (1 + d.opex_change_pct / 100)
    operating_income = gross_profit - opex

    return {
        "revenue": revenue,
        "cogs": cogs,
        "gross_profit": gross_profit,
        "opex": opex,
        "operating_income": operating_income,
        "gross_margin_pct": gross_profit / revenue * 100,
        "operating_margin_pct": operating_income / revenue * 100,
    }


def compare_scenarios(base, scenarios=SCENARIOS):
    """Run every scenario and return one comparison table in $ millions."""
    rows = {}
    for name, d in scenarios.items():
        r = run_scenario(base, d)
        rows[name] = {
            "revenue_m": r["revenue"] / 1e6,
            "gross_profit_m": r["gross_profit"] / 1e6,
            "opex_m": r["opex"] / 1e6,
            "operating_income_m": r["operating_income"] / 1e6,
            "gross_margin_pct": r["gross_margin_pct"],
            "operating_margin_pct": r["operating_margin_pct"],
        }
    return pd.DataFrame(rows).T.round(1)


def main():
    base = load_baseline()

    # Sanity check: the base scenario must reproduce the actual quarter exactly
    check = run_scenario(base, Drivers())
    assert abs(check["operating_income"] - base["operating_income"]) < 1_000, \
        "Base scenario does not match actual operating income"

    print(f"Baseline quarter: {base['quarter']}\n")
    print("Scenario drivers (% change vs baseline):")
    print(pd.DataFrame({k: asdict(v) for k, v in SCENARIOS.items()}).T, "\n")
    print("Results ($ millions, margins in %):")
    print(compare_scenarios(base))


if __name__ == "__main__":
    main()
