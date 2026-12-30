"""Accuracy check: every number Claude writes must exist in the data it was given."""
import re

NUMBER = re.compile(r"\d[\d,]*\.?\d*")
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
QUARTER_LABEL = re.compile(r"\b[QH][1-4]\b")


def numbers_in_text(text):
    """Find every number in a piece of text, ignoring dates and labels like Q3."""
    text = ISO_DATE.sub(" ", text)
    text = QUARTER_LABEL.sub(" ", text)
    found = []
    for match in NUMBER.finditer(text):
        raw = match.group().replace(",", "").rstrip(".")
        try:
            found.append(float(raw))
        except ValueError:
            continue
    return found


def numbers_in_data(obj, found=None):
    """Collect every number in the data Claude received, including numbers inside text."""
    if found is None:
        found = set()
    if isinstance(obj, bool):
        return found
    if isinstance(obj, (int, float)):
        found.add(round(abs(float(obj)), 1))
    elif isinstance(obj, str):
        for value in numbers_in_text(obj):
            found.add(round(value, 1))
    elif isinstance(obj, dict):
        for value in obj.values():
            numbers_in_data(value, found)
    elif isinstance(obj, (list, tuple)):
        for value in obj:
            numbers_in_data(value, found)
    return found


def check_accuracy(text, data, tolerance=0.05):
    """Compare every number in Claude's text against the data it was given."""
    allowed = numbers_in_data(data)
    verified, unverified = [], []
    for value in numbers_in_text(text):
        if value.is_integer() and 1900 <= value <= 2100:  # skip years
            continue
        if any(abs(value - a) <= tolerance for a in allowed):
            verified.append(value)
        else:
            unverified.append(value)
    return {"passed": not unverified, "verified": verified, "unverified": unverified}


if __name__ == "__main__":
    data = {"scenario": {"revenue_m": 337.6, "change": {"operating_income_m": 31.3}}}
    good = "Revenue rises to $337.6 million and operating income is up $31.3 million in 2026."
    bad = "Revenue rises to $337.6 million and operating income is up $40.0 million."
    print("Good text:", check_accuracy(good, data))
    print("Bad text: ", check_accuracy(bad, data))