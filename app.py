"""Plan Lens: AI scenario simulator for semiconductor finance.

The model calculates every number. Claude only explains the finished results.
"""
import json
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from planlens import tools

load_dotenv()
st.set_page_config(page_title="Plan Lens", page_icon="📊", layout="wide")

MODEL = os.getenv("PLANLENS_MODEL", "claude-sonnet-5-6")

SYSTEM_PROMPT = """You are a finance analyst explaining a scenario model for Lattice Semiconductor
to a finance leadership audience.
Rules:
- Use ONLY the numbers in the JSON you are given. Never calculate, estimate or create new figures.
- Money is in USD millions, margins in %, and margin changes in percentage points.
- Explain what changed, why it changed (for example operating leverage: opex does not move with
  volume), and one risk or caveat.
- If a data warning matters for this scenario (for example the baseline quarter includes an
  acquisition or is a 14-week quarter), mention it.
- Plain English, under 180 words, no headings."""

LABELS = {
    "revenue_m": "Revenue ($M)",
    "cogs_m": "Cost of goods ($M)",
    "gross_profit_m": "Gross profit ($M)",
    "opex_m": "Opex ($M)",
    "operating_income_m": "Operating income ($M)",
    "gross_margin_pct": "Gross margin (%)",
    "operating_margin_pct": "Operating margin (%)",
}


def get_api_key():
    """Read the key from .env locally, or from Streamlit secrets once deployed."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return key
    try:
        return st.secrets["ANTHROPIC_API_KEY"]
    except Exception:
        return None


def explain_with_claude(result, checks):
    """Send the finished numbers to Claude and get a plain English explanation."""
    import anthropic

    client = anthropic.Anthropic(api_key=get_api_key())
    payload = {
        "scenario": result,
        "data_warnings": [c for c in checks["checks"] if c["status"] == "WARN"],
    }
    message = client.messages.create(
        model=MODEL,
        max_tokens=600,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user",
                   "content": "Explain this scenario result:\n" + json.dumps(payload, indent=2)}],
    )
    return "".join(block.text for block in message.content if block.type == "text")


# ---------- Header ----------
st.title("Plan Lens")
st.caption("AI scenario simulator for semiconductor finance · Lattice Semiconductor data from "
           "SEC filings · The model calculates, Claude explains.")

# ---------- Sidebar: drivers ----------
quarters = tools.list_quarters()["quarters"]
with st.sidebar:
    st.header("Scenario drivers")
    quarter = st.selectbox("Baseline quarter", quarters[::-1], index=0)
    demand = st.slider("Demand (units sold), %", -50, 50, 0)
    price = st.slider("Average selling price, %", -50, 50, 0)
    unit_cost = st.slider("Cost per unit, %", -50, 50, 0)
    opex = st.slider("Operating expenses, %", -50, 50, 0)

# ---------- Run the model ----------
result = tools.run_what_if(demand, price, unit_cost, opex, quarter)
base, scen, chg = result["baseline"], result["scenario"], result["change"]
checks = tools.get_data_checks()

st.subheader(f"Scenario vs baseline quarter ending {result['baseline_quarter']}")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Revenue ($M)", f"{scen['revenue_m']:,.1f}", f"{chg['revenue_m']:+,.1f}")
c2.metric("Gross margin (%)", f"{scen['gross_margin_pct']:.1f}", f"{chg['gross_margin_pct']:+.1f} pts")
c3.metric("Opex ($M)", f"{scen['opex_m']:,.1f}", f"{chg['opex_m']:+,.1f}", delta_color="inverse")
c4.metric("Operating income ($M)", f"{scen['operating_income_m']:,.1f}",
          f"{chg['operating_income_m']:+,.1f}")

table = pd.DataFrame({"Baseline": base, "Scenario": scen, "Change": chg}).rename(index=LABELS)
st.dataframe(table)

with st.expander("Formulas used"):
    for name, formula in result["formulas"].items():
        st.markdown(f"- **{name}**: {formula}")

# ---------- AI explanation ----------
st.subheader("AI explanation")
if get_api_key():
    if st.button("Explain this scenario with Claude"):
        with st.spinner("Claude is reading the model's numbers..."):
            try:
                st.write(explain_with_claude(result, checks))
            except Exception as e:
                st.error(f"Claude call failed: {e}")
else:
    st.info("Add ANTHROPIC_API_KEY to your .env file to turn on AI explanations.")

# ---------- Preset scenarios ----------
st.subheader("Preset scenarios")
presets = tools.compare_scenarios(quarter)["scenarios"]
preset_table = pd.DataFrame({name: v["results"] for name, v in presets.items()}).T
st.dataframe(preset_table.rename(columns=LABELS))

# ---------- History ----------
st.subheader("History from SEC filings")
history = pd.DataFrame(tools.get_history()["quarters"]).set_index("quarter")
st.bar_chart(history[["revenue_m", "operating_income_m"]].rename(columns=LABELS))
st.line_chart(history[["gross_margin_pct"]].rename(columns=LABELS))

# ---------- Data checks ----------
st.subheader("Data quality checks")
st.dataframe(pd.DataFrame(checks["checks"]), hide_index=True)