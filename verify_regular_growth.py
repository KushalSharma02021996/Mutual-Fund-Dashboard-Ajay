import csv
import re
import urllib.request
from collections import Counter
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
        parts = line.split(";")
        # AMFI NAV rows contain six fields.
        if len(parts) < 6:
            continue
        code = parts[0].strip()
        if not code.isdigit():
            continue
        schemes[code] = {
            "isin1": parts[1].strip(),
            "isin2": parts[2].strip(),
            "name": parts[3].strip(),
            "nav": parts[4].strip(),
            "date": parts[5].strip()
        }
    print(f"AMFI scheme records parsed: {len(schemes)}", flush=True)
    if len(schemes) < 1000:
        raise RuntimeError("AMFI data appears incomplete.")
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
        return "REVIEW", "Code absent from current AMFI NAV", None
    name = scheme["name"]
    lower = name.lower()
    if re.search(r"\bdirect\b", lower):
        return "REJECT", "Direct plan identified", scheme
    if re.search(r"\bidcw\b|\bdividend\b", lower):
        return "REJECT", "IDCW/dividend option identified", scheme
    if "growth" not in lower:
        return "REVIEW", "Growth option not explicit", scheme
    fund = normalize(row.get("fund_name", ""))
    actual = normalize(name)
    if fund not in actual:
        return "REVIEW", "Fund identity needs confirmation", scheme
    # Absence of 'Direct' does not prove Regular.
    if "regular" not in lower:
        return "REVIEW", "Regular plan needs ISIN confirmation", scheme
    return (
        "CANDIDATE PASS",
        "Name and plan appear consistent; ISIN review pending",
        scheme
    )
def main():
    schemes = get_amfi_data()
    with open(INPUT, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 251:
        raise RuntimeError(
            f"Expected 251 funds, found {len(rows)}"
        )
    results = []
    for row in rows:
        status, reason, scheme = verify(row, schemes)
        results.append({
            "category": row.get("category", ""),
            "fund_name": row.get("fund_name", ""),
            "candidate_code": (
                row.get("verified_scheme_code", "").strip()
                or row.get("candidate_scheme_code", "").strip()
            ),
            "amfi_name": scheme["name"] if scheme else "",
            "amfi_isin": scheme["isin1"] if scheme else "",
            "amfi_isin2": scheme["isin2"] if scheme else "",
            "nav_date": scheme["date"] if scheme else "",
            "status": status,
            "reason": reason
        })
    with open(
        OUTPUT, "w", newline="", encoding="utf-8-sig"
    ) as f:
        writer = csv.DictWriter(
            f, fieldnames=results[0].keys()
        )
        writer.writeheader()
        writer.writerows(results)
    counts = Counter(r["status"] for r in results)
    print(f"Funds checked: {len(results)}")
    for status in ["CANDIDATE PASS", "REVIEW", "REJECT"]:
        print(f"{status}: {counts[status]}")
    print(f"Report generated: {OUTPUT}")
if __name__ == "__main__":
    main()
