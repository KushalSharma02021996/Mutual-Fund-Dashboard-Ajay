import csv
import re
import urllib.request
from collections import Counter
from datetime import datetime
INPUT = "Ajay_MF_251_Validation_Review_Clean.csv"
OUTPUT = "regular_growth_verification.csv"
AMFI_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
def normalize(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())
def get_amfi_data():
    request = urllib.request.Request(
        AMFI_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        text = response.read().decode(
            "utf-8-sig", errors="replace"
        )
    schemes = {}
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(";")]
        if len(parts) < 6:
            continue
        code = parts[0]
        if not code.isdigit():
            continue
        name = parts[3]
        option = ""
        if len(parts) >= 8:
            option = parts[5]
            nav = parts[6]
            nav_date = parts[7]
        else:
            nav = parts[4]
            nav_date = parts[5]
        schemes[code] = {
            "isin1": parts[1],
            "isin2": parts[2],
            "name": name,
            "option": option,
            "nav": nav,
            "nav_date": nav_date
        }
    print(
        f"AMFI scheme records parsed: {len(schemes)}",
        flush=True
    )
    if len(schemes) < 1000:
        raise RuntimeError(
            "AMFI data appears incomplete."
        )
    return schemes
def verify(row, schemes):
    code = (
        row.get("verified_scheme_code", "").strip()
        or row.get("candidate_scheme_code", "").strip()
    )
    if not code:
        return "REVIEW", "Missing scheme code", None
    scheme = schemes.get(code)
    if not scheme:
        return "REVIEW", "Code absent from AMFI NAV", None
    name = scheme["name"]
    option = scheme["option"]
    combined = (name + " " + option).lower()
    if re.search(r"\bdirect\b", combined):
        return "REJECT", "Direct plan identified", scheme
    if re.search(r"\bidcw\b|\bdividend\b", combined):
        return "REJECT", "IDCW/dividend identified", scheme
    if "growth" not in combined:
        return "REVIEW", "Growth option not explicit", scheme
    fund = normalize(row.get("fund_name", ""))
    actual = normalize(name)
    if not fund or fund not in actual:
        return "REVIEW", "Fund identity needs confirmation", scheme
    if "regular" not in combined:
        return (
            "REVIEW",
            "Regular plan needs ISIN confirmation",
            scheme
        )
    return (
        "CANDIDATE PASS",
        "Preliminary match; independent ISIN review pending",
        scheme
    )
def main():
    schemes = get_amfi_data()
    with open(
        INPUT,
        newline="",
        encoding="utf-8-sig"
    ) as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 251:
        raise RuntimeError(
            f"Expected 251 funds, found {len(rows)}"
        )
    results = []
    for row in rows:
        status, reason, scheme = verify(row, schemes)
        code = (
            row.get("verified_scheme_code", "").strip()
            or row.get("candidate_scheme_code", "").strip()
        )
        results.append({
            "category": row.get("category", ""),
            "fund_name": row.get("fund_name", ""),
            "candidate_code": code,
            "amfi_name": scheme["name"] if scheme else "",
            "amfi_option": scheme["option"] if scheme else "",
            "amfi_isin": scheme["isin1"] if scheme else "",
            "amfi_isin2": scheme["isin2"] if scheme else "",
            "nav": scheme["nav"] if scheme else "",
            "nav_date": scheme["nav_date"] if scheme else "",
            "status": status,
            "reason": reason
        })
    fieldnames = [
        "category",
        "fund_name",
        "candidate_code",
        "amfi_name",
        "amfi_option",
        "amfi_isin",
        "amfi_isin2",
        "nav",
        "nav_date",
        "status",
        "reason"
    ]
    with open(
        OUTPUT,
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(
            f,
            fieldnames=fieldnames
        )
        writer.writeheader()
        writer.writerows(results)
    counts = Counter(
        row["status"] for row in results
    )
    print(f"Funds checked: {len(results)}")
    for status in [
        "CANDIDATE PASS",
        "REVIEW",
        "REJECT"
    ]:
        print(f"{status}: {counts[status]}")
    print(f"Report generated: {OUTPUT}")
if __name__ == "__main__":
    main()
