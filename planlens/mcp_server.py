"""MCP server for Plan Lens.

Gives Claude six tools that call the Plan Lens model. Claude gets exact
numbers from these tools and only explains them, it never calculates.
"""
import os
import sys
from pathlib import Path
from typing import Optional

# Claude Desktop may start this file from any folder, so point Python at the
# project folder first. This makes imports and the data/ path work.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from mcp.server.mcpserver import MCPServer  # noqa: E402
from planlens import tools  # noqa: E402

mcp = MCPServer("plan-lens", version="0.1.0")


@mcp.tool()
def list_quarters() -> dict:
    """List the quarters available as a baseline (quarter end dates, oldest first).
    Use this before choosing a baseline quarter other than the latest one."""
    return tools.list_quarters()


@mcp.tool()
def get_history() -> dict:
    """Get Lattice Semiconductor's last 12 quarters of actual results from SEC filings:
    revenue, gross profit, opex, operating income (USD millions) and gross margin (%).
    Use this for trends and past performance questions."""
    return tools.get_history()


@mcp.tool()
def get_baseline(quarter: Optional[str] = None) -> dict:
    """Get the actual results of the baseline quarter that scenarios start from.
    quarter: a quarter end date like '2026-10-03'. Leave empty for the latest quarter."""
    return tools.get_baseline(quarter)


@mcp.tool()
def run_what_if(
    demand_change_pct: float = 0.0,
    price_change_pct: float = 0.0,
    unit_cost_change_pct: float = 0.0,
    opex_change_pct: float = 0.0,
    quarter: Optional[str] = None,
) -> dict:
    """Run a what-if scenario on Lattice's results. Returns the baseline, the scenario,
    the change, and the formulas used. Use this for any 'what happens if' question.

    demand_change_pct: % change in units sold (for example -15 for a 15% drop).
    price_change_pct: % change in average selling price.
    unit_cost_change_pct: % change in the cost to make each unit.
    opex_change_pct: % change in operating expenses.
    Each driver must be between -50 and 50.
    quarter: baseline quarter end date, or empty for the latest quarter.

    Always report the numbers exactly as returned. Do not calculate new figures."""
    return tools.run_what_if(demand_change_pct, price_change_pct,
                             unit_cost_change_pct, opex_change_pct, quarter)


@mcp.tool()
def compare_scenarios(quarter: Optional[str] = None) -> dict:
    """Compare the three preset scenarios side by side: base (no change), upside
    (demand +10%, price +3%, opex +5%) and downside (demand -15%, price -2%,
    unit cost +3%). Use this for a quick range of outcomes."""
    return tools.compare_scenarios(quarter)


@mcp.tool()
def get_data_checks() -> dict:
    """Get the data quality report for the SEC data: which checks passed or failed,
    and warnings with explanations (for example a 14-week quarter or a big revenue
    jump). Use this when asked whether the data can be trusted or why a number looks unusual."""
    return tools.get_data_checks()


if __name__ == "__main__":
    mcp.run()