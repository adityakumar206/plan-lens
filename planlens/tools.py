"""Tools that both the MCP server and the Streamlit app call.

Every tool returns plain data (dicts and lists), with money in USD millions
rounded to one decimal, so Claude and the app always show the same numbers.
"""
import json
from dataclasses import asdict

try:  # works when imported from the project folder (app, MCP server)
    from planlens.model import Drivers, SCENARIOS, FORMULAS, load_baseline, run_scenario
    from planlens.checks import run_checks
    from planlens.data_source import load_quarterly, current_source
except ImportError:  # works when this file is run directly with the play button
    from model import Drivers, SCENARIOS, FORMULAS, load_baseline, run_scenario
    from checks import run_checks
    from data_source import load_quarterly, current_source

LIMIT = 50  # drivers must stay between -50% and +50%


def _m(value):
    """Convert dollars to millions, rounded to one decimal."""
    return round(value / 1e6, 1)


def _results_m(r):
    """Format one scenario result in $ millions and %."""
    return {
        "revenue_m": _m(r["revenue"]),
        "cogs_m": _m(r["cogs"]),
        "gross_profit_m": _m(r["gross_profit"]),
        "opex_m": _m(r["opex"]),
        "operating_income_m": _m(r["operating_income"]),
        "gross_margin_pct": round(r["gross_margin_pct"], 1),
        "operating_margin_pct": round(r["operating_margin_pct"], 1),
    }


def list_quarters():
    """Which quarters can be used as a baseline."""
    df = load_quarterly()
    return {"quarters": [str(d.date()) for d in df.index], "data_source": current_source()}


def get_history():
    """The quarterly history, in $ millions."""
    df = load_quarterly()
    rows = []
    for d, row in df.iterrows():
        rows.append({
            "quarter": str(d.date()),
            "revenue_m": _m(row["revenue"]),
            "gross_profit_m": _m(row["gross_profit"]),
            "opex_m": _m(row["opex"]),
            "operating_income_m": _m(row["operating_income"]),
            "gross_margin_pct": round(float(row["gross_margin_pct"]), 1),
        })
    return {"unit": "USD millions; margins in %", "data_source": current_source(),
            "quarters": rows}


def get_baseline(quarter=None):
    """The starting quarter's actual results."""
    base = load_baseline(quarter)
    result = run_scenario(base, Drivers())
    return {"quarter": base["quarter"], "unit": "USD millions; margins in %",
            "data_source": current_source(), **_results_m(result)}


def run_what_if(demand_change_pct=0.0, price_change_pct=0.0,
                unit_cost_change_pct=0.0, opex_change_pct=0.0, quarter=None):
    """Apply driver changes and return the baseline, the scenario, and the change."""
    drivers = Drivers(
        demand_change_pct=float(demand_change_pct),
        price_change_pct=float(price_change_pct),
        unit_cost_change_pct=float(unit_cost_change_pct),
        opex_change_pct=float(opex_change_pct),
    )
    for name, value in asdict(drivers).items():
        if not -LIMIT <= value <= LIMIT:
            raise ValueError(f"{name} must be between -{LIMIT} and {LIMIT}, got {value}")

    base = load_baseline(quarter)
    before = _results_m(run_scenario(base, Drivers()))
    after = _results_m(run_scenario(base, drivers))
    change = {k: round(after[k] - before[k], 1) for k in after}

    return {
        "baseline_quarter": base["quarter"],
        "data_source": current_source(),
        "unit": "USD millions; margins in %; margin changes in percentage points",
        "drivers_pct": asdict(drivers),
        "baseline": before,
        "scenario": after,
        "change": change,
        "formulas": FORMULAS,
    }


def compare_scenarios(quarter=None):
    """Run the preset base, upside and downside scenarios."""
    base = load_baseline(quarter)
    out = {}
    for name, d in SCENARIOS.items():
        out[name] = {"drivers_pct": asdict(d),
                     "results": _results_m(run_scenario(base, d))}
    return {"baseline_quarter": base["quarter"], "data_source": current_source(),
            "unit": "USD millions; margins in %", "scenarios": out}


def get_data_checks():
    """The data quality report: passes, failures and warnings."""
    report = run_checks(load_quarterly())
    return {
        "all_passed": bool(not (report["status"] == "FAIL").any()),
        "data_source": current_source(),
        "checks": report.to_dict(orient="records"),
    }


if __name__ == "__main__":
    print("Data source:", current_source())
    print(json.dumps(run_what_if(demand_change_pct=-15), indent=2))
