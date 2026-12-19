#!/usr/bin/env python3
"""Refresh approved Regular Growth funds using AMFI latest NAV and MFapi history."""
import csv
import datetime as dt
import json
import pathlib
import re
import time
import urllib.request

BASE = pathlib.Path(__file__).resolve().parent
MAPPING = BASE / "scheme_codes.csv"
OUTPUT = BASE / "nav_updates.json"
AMFI_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
HEADERS = {"User-Agent": "Mozilla/5.0"}


def request_bytes(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read()


def parse_amfi_date(value):
    for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            pass
    raise ValueError("Unrecognized AMFI NAV date")


def load_amfi():
    text = request_bytes(AMFI_URL).decode("utf-8-sig", errors="replace")
    result = {}
    for line in text.splitlines():
        parts = [v.strip() for v in line.split(";")]
        if len(parts) < 6 or not parts[0].isdigit():
            continue
        # AMFI standard: code, ISIN1, ISIN2, scheme name, NAV, date.
        # Some alternative exports contain extra option columns.
        nav_idx, date_idx = (4, 5) if len(parts) == 6 else (6, 7)
        if len(parts) <= date_idx:
            continue
        try:
            nav = float(parts[nav_idx])
            date = parse_amfi_date(parts[date_idx])
            if nav <= 0:
                continue
        except (ValueError, TypeError):
            continue
        result[parts[0]] = {
            "name": parts[3], "isin1": parts[1], "isin2": parts[2],
            "option": parts[5] if date_idx == 7 else "",
            "nav": nav, "date": date,
        }
    if len(result) < 1000:
        raise RuntimeError(f"AMFI parsing incomplete: {len(result)} NAV records")
    print(f"AMFI NAV records: {len(result)}", flush=True)
    return result


def load_history(code):
    obj = json.loads(request_bytes(f"https://api.mfapi.in/mf/{code}"))
    return obj.get("data", []), obj.get("meta", {})


def compute_returns(history, current_nav, current_date):
    by_date = {}
    for item in history:
        try:
            day = dt.datetime.strptime(item["date"], "%d-%m-%Y").date()
            value = float(item["nav"])
            if value > 0 and day <= current_date:
                by_date[day] = value
        except (KeyError, ValueError, TypeError):
            continue
    if not by_date:
        return None
    points = sorted(by_date.items(), reverse=True)
    output = []
    for years in (1, 3, 5, 10):
        target = current_date - dt.timedelta(days=round(years * 365.25))
        prev = next(((day, value) for day, value in points if day <= target), None)
        if prev is None or (target - prev[0]).days > 10:
            output.append(None)
        else:
            days = (current_date - prev[0]).days
            output.append(round(((current_nav / prev[1]) ** (365.25 / days) - 1) * 100, 5))
    first_day, first_nav = points[-1]
    days = (current_date - first_day).days
    output.append(round(((current_nav / first_nav) ** (365.25 / days) - 1) * 100, 5)
                  if days >= 365 else None)
    return output


def main():
    with MAPPING.open(newline="", encoding="utf-8-sig") as file:
        mappings = list(csv.DictReader(file))
    approved = [row for row in mappings if row.get("mfapi_scheme_code", "").strip()
                and row.get("verified_regular_growth", "").strip().lower() == "yes"]
    print(f"Mappings: {len(mappings)}; approved: {len(approved)}", flush=True)
    if not approved:
        raise RuntimeError("No approved scheme mappings; nothing to refresh")
    amfi = load_amfi()
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    updates = dict(old.get("funds", {}))
    successes, failures = 0, []
    for row in approved:
        code = row["mfapi_scheme_code"].strip()
        key = row["category"] + "|" + row["fund_name"]
        try:
            scheme = amfi.get(code)
            if not scheme:
                raise ValueError("Code missing from AMFI NAV")
            history, meta = load_history(code)
            meta_name = meta.get("scheme_name", "")
            combined = (scheme["name"] + " " + scheme["option"] + " " + meta_name).lower()
            if re.search(r"\bdirect\b|\bidcw\b|\bdividend\b", combined):
                raise ValueError("Direct or IDCW/dividend indicator found")
            values = compute_returns(history, scheme["nav"], scheme["date"])
            if values is None or all(v is None for v in values):
                raise ValueError("Insufficient historical NAV observations")
            previous_date = updates.get(key, {}).get("nav_date", "")
            new_date = scheme["date"].isoformat()
            if previous_date and previous_date > new_date:
                print("SKIP older NAV:", key)
                continue
            updates[key] = {"returns": values, "nav": scheme["nav"],
                            "nav_date": new_date, "scheme_code": code}
            successes += 1
            print("UPDATED:", key, new_date)
        except Exception as exc:
            failures.append(f"{key}: {exc}")
        time.sleep(0.15)
    for failure in failures:
        print("WARNING:", failure)
    print(f"Updated: {successes}; failed: {len(failures)}; not approved: {len(mappings)-len(approved)}")
    if not successes:
        raise RuntimeError("No approved NAV records updated; existing data preserved")
    dates = [v.get("nav_date", "") for v in updates.values() if isinstance(v, dict)]
    output = {"generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
              "latest_nav_date": max(dates, default=""), "funds": updates}
    temp = OUTPUT.with_name(OUTPUT.name + ".tmp")
    temp.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(OUTPUT)


if __name__ == "__main__":
    main()
