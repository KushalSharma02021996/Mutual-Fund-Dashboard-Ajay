import csv
import re
import urllib.request
from pathlib import Path
INPUT_FILE = "Ajay_MF_Final_Validation_Audit.csv"
OUTPUT_FILE = "amfi_validation_results.csv"
AMFI_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
def normalize(text):
    return re.sub(r"[^a-z0-9]", "", str(text).lower())
def get_amfi_data():
    request = urllib.request.Request(
        AMFI_URL,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        content = response.read().decode(
            "utf-8-sig", errors="replace"
        )
    schemes = {}
    for line in content.splitlines():
        parts = line.split(";")
        if len(parts) < 8:
            continue
        code = parts[0].strip()
        if not code.isdigit():
            continue
        schemes[code] = {
            "isin": parts[1].strip(),
            "name": parts[3].strip(),
            "option": parts[5].strip(),
            "nav": parts[6].strip(),
            "date": parts[7].strip()
        }
    if not schemes:
        raise RuntimeError("No AMFI schemes were retrieved.")
    return schemes

def validate(row, schemes):
    code = (
        row.get("proposed_scheme_code", "")
        .strip()
    )
    fund = row.get("fund_name", "").strip()
    if not code:
        return "REVIEW", "Missing scheme code", "", "", ""
    if code not in schemes:
        return "REVIEW", "Code not found in AMFI listing", "", "", ""
    scheme = schemes[code]
    name = scheme["name"]
    lower = name.lower()
    if "direct" in lower:
        return "REJECT", "Direct plan detected", name, scheme["isin"], scheme["date"]
    if "idcw" in lower or "dividend" in lower:
        return "REJECT", "IDCW or dividend option detected", name, scheme["isin"], scheme["date"]
    if "growth" not in scheme["option"].lower():
        return "REVIEW", "Growth option not explicit", name, scheme["isin"], scheme["date"]
    if "regular" not in lower and "direct" not in lower:
        return "REVIEW", "Regular plan not explicit", name, scheme["isin"], scheme["date"]
    if normalize(fund) not in normalize(name):
        return "REVIEW", "Fund name requires identity check", name, scheme["isin"], scheme["date"]
    return "CANDIDATE PASS", "AMFI code, name and plan checks passed; final ISIN and history review required", name, scheme["isin"], scheme["date"]
def main():
    schemes = get_amfi_data()
    with open(INPUT_FILE, newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))
    if len(rows) != 251:
        raise RuntimeError(
            f"Expected 251 funds, found {len(rows)}"
        )
    results = []
    for row in rows:
        status, reason, name, isin, nav_date = validate(
            row, schemes
        )
        results.append({
            "category": row.get("category", ""),
            "fund_name": row.get("fund_name", ""),
            "candidate_code": row.get("proposed_scheme_code", ""),
            "amfi_scheme_name": name,
            "amfi_isin": isin,
            "nav_date": nav_date,
            "validation_status": status,
            "validation_reason": reason
        })
    with open(
        OUTPUT_FILE, "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)
    print("Validation completed.")
    print(f"Funds reviewed: {len(results)}")
    for status in ["CANDIDATE PASS", "REVIEW", "REJECT"]:
        count = sum(
            r["validation_status"] == status
            for r in results
        )
        print(f"{status}: {count}")
    print(f"Report saved: {OUTPUT_FILE}")
if __name__ == "__main__":
    main()

