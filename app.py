"""Plan Lens: AI scenario simulator for semiconductor finance.

The model calculates every number. Claude only explains the finished results,
and an accuracy check verifies every number Claude writes.
"""
import json
import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from planlens import tools
from planlens.accuracy import check_accuracy
from planlens.audit import log_event, read_recent

load_dotenv()
st.set_page_config(page_title="Plan Lens", page_icon="📊", layout="wide")

MODEL = os.getenv("PLANLENS_MODEL", "claude-sonnet-5-6")
MAX_TOKENS = 2000

BASE_RULES = """Rules:
- Use ONLY the numbers in the JSON you are given. Never calculate, estimate or create new figures.
- Money is in USD millions, margins in %, and margin changes in percentage points.
- If a data warning or analyst note matters (for example the baseline quarter includes an
  acquisition or is a 14-week quarter), mention it."""

EXPLAIN_PROMPT = f"""You are a finance analyst explaining a scenario model for Lattice Semiconductor
to a finance leadership audience.
{BASE_RULES}
- Explain what changed, why it changed (for example operating leverage: opex does not move with
  volume), and one risk or caveat.
- Plain English, under 180 words, no headings."""

MEMO_PROMPT = f"""You are a finance analyst writing a one-page scenario memo for Lattice
Semiconductor's finance leadership.
{BASE_RULES}
Format, in Markdown:
- A bold subject line.
- Summary: 2 to 3 sentences.
- A table comparing the base, upside, downside and custom scenarios on revenue, gross margin,
  opex and operating income, using the given numbers exactly.
- Key drivers: 2 to 3 bullets on what moves operating income most.
- Risks and caveats: 2 bullets.
- What to monitor: 2 bullets, with no new numbers.
Under 350 words."""

# Verified context that the numbers alone can't show. Each note names its source.
ANALYST_NOTES = [
    "Lattice completed its acquisition of AMI on July 27, 2026. The quarter ending 2026-10-03 "
    "includes AMI from that date; earlier quarters do not. AMI contributed about $39.1 million "
    "of revenue in that partial quarter. (Source: Lattice Q3 2026 earnings release and 8-K.)",
    "The quarter ending 2026-01-03 has 14 weeks instead of 13, because fiscal 2025 was a "
    "53-week year. (Source: Lattice fiscal calendar in SEC filings.)",
]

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


def ask_claude(system_prompt, instruction, payload):
    """Send finished numbers to Claude. Returns text, whether it was cut off, and token usage."""
    import anthropic

    client = anthropic.Anthropic(api_key=get_api_key())
    message = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=system_prompt,
        messages=[{"role": "user",
                   "content": instruction + "\n" + json.dumps(payload, indent=2)}],
    )
    text = "".join(block.text for block in message.content if block.type == "text")
    usage = {"input_tokens": message.usage.input_tokens,
             "output_tokens": message.usage.output_tokens}
    return text, message.stop_reason == "max_tokens", usage


def show_checked(kind, text, was_cut_off, usage, payload):
    """Display Claude's text, run the accuracy check, and write the audit log."""
    if was_cut_off:
        st.warning("The response hit the length limit and was cut off.")
    accuracy = check_accuracy(text, payload)
    if accuracy["passed"]:
        st.success(f"Accuracy check passed: all {len(accuracy['verified'])} numbers "
                   "match the model's output.")
    else:
        st.error(f"Accuracy check failed: {accuracy['unverified']} "
                 "do not appear in the model's output.")
    log_event({
        "type": kind,
        "model": MODEL,
        "baseline_quarter": result["baseline_quarter"],
        "drivers_pct": result["drivers_pct"],
        "text": text,
        "accuracy_passed": accuracy["passed"],
        "unverified_numbers": accuracy["unverified"],
        "cut_off": was_cut_off,
        **usage,
    })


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
presets = tools.compare_scenarios(quarter)
warnings = [c for c in checks["checks"] if c["status"] == "WARN"]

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

# ---------- AI: explanation and memo ----------
st.subheader("AI explanation and leadership memo")
if get_api_key():
    col_a, col_b = st.columns(2)
    explain_clicked = col_a.button("Explain this scenario with Claude")
    memo_clicked = col_b.button("Write a leadership memo")

    if explain_clicked:
        payload = {"scenario": result, "data_warnings": warnings, "analyst_notes": ANALYST_NOTES}
        with st.spinner("Claude is reading the model's numbers..."):
            try:
                text, cut, usage = ask_claude(EXPLAIN_PROMPT, "Explain this scenario result:", payload)
                st.write(text)
                show_checked("explanation", text, cut, usage, payload)
            except Exception as e:
                st.error(f"Claude call failed: {e}")

    if memo_clicked:
        payload = {"custom_scenario": result, "preset_scenarios": presets,
                   "data_warnings": warnings, "analyst_notes": ANALYST_NOTES}
        with st.spinner("Claude is writing the memo from the model's numbers..."):
            try:
                text, cut, usage = ask_claude(MEMO_PROMPT, "Write the scenario memo:", payload)
                st.markdown(text)
                show_checked("memo", text, cut, usage, payload)
                st.download_button("Download memo (.md)", text,
                                   file_name=f"plan_lens_memo_{result['baseline_quarter']}.md")
            except Exception as e:
                st.error(f"Claude call failed: {e}")
else:
    st.info("Add ANTHROPIC_API_KEY to your .env file to turn on AI explanations.")

with st.expander("Analyst notes Claude receives"):
    for note in ANALYST_NOTES:
        st.markdown(f"- {note}")

with st.expander("Audit log (last 10 AI responses)"):
    recent = read_recent(10)
    if recent:
        log_table = pd.DataFrame([{
            "time (UTC)": r.get("timestamp"),
            "type": r.get("type", "explanation"),
            "quarter": r.get("baseline_quarter"),
            "drivers": r.get("drivers_pct"),
            "accuracy passed": r.get("accuracy_passed"),
            "tokens in/out": f"{r.get('input_tokens')}/{r.get('output_tokens')}",
        } for r in recent])
        st.dataframe(log_table, hide_index=True)
    else:
        st.write("No AI responses logged yet.")

# ---------- Preset scenarios ----------
st.subheader("Preset scenarios")
preset_table = pd.DataFrame({n: v["results"] for n, v in presets["scenarios"].items()}).T
st.dataframe(preset_table.rename(columns=LABELS))

# ---------- History ----------
st.subheader("History from SEC filings")
history = pd.DataFrame(tools.get_history()["quarters"]).set_index("quarter")
st.bar_chart(history[["revenue_m", "operating_income_m"]].rename(columns=LABELS), stack=False)
st.line_chart(history[["gross_margin_pct"]].rename(columns=LABELS))

# ---------- Data checks ----------
st.subheader("Data quality checks")
st.dataframe(pd.DataFrame(checks["checks"]), hide_index=True)