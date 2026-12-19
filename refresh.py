#!/usr/bin/env python3
"""
Daily Mutual Fund Dashboard Refresh
Latest NAV source: AMFI
Historical NAV source: MFapi
Only approved Regular Growth mappings are refreshed.
Unverified funds remain unchanged.
"""
import csv
import json
import datetime
import urllib.request
import time
import pathlib
BASE = pathlib.Path(__file__).resolve().parent
MAPPING_FILE = BASE / "scheme_codes.csv"
OUTPUT_FILE = BASE / "nav_updates.json"
AMFI_URL = "https://portal.amfiindia.com/spages/NAVAll.txt"
HEADERS = {
    "User-Agent": "Mozilla/5.0"
}
def download_json(url):
    request = urllib.request.Request(
        url,
        headers=HEADERS
    )
    with urllib.request.urlopen(
        request,
        timeout=60
    ) as response:
        return json.load(response)
def get_amfi_nav():
    request = urllib.request.Request(
        AMFI_URL,
        headers=HEADERS
    )
    with urllib.request.urlopen(
        request,
        timeout=60
    ) as response:
        text = response.read().decode(
            "utf-8-sig",
            errors="replace"
        )
    schemes = {}
    for line in text.splitlines():
        parts = [p.strip() for p in line.split(";")]
        if len(parts) < 6:
            continue
        code = parts[0]
        if not code.isdigit():
            continue
        if len(parts) >= 8:
            nav = parts[6]
            nav_date = parts[7]
            option = parts[5]
        else:
            nav = parts[4]
            nav_date = parts[5]
            option = ""
        try:
            nav_value = float(nav)
            date_value = datetime.datetime.strptime(
                nav_date,
                "%d-%b-%Y"
            ).date()
        except (ValueError, TypeError):
            continue
        if nav_value <= 0:
            continue
        schemes[code] = {
            "name": parts[3],
            "option": option,
            "nav": nav_value,
            "date": date_value
        }
    if len(schemes) < 1000:
        raise RuntimeError(
            "AMFI NAV data appears incomplete."
        )
    return schemes
def parse_date(value):
    return datetime.datetime.strptime(
        value,
        "%d-%m-%Y"
    ).date()
def annual_return(current, previous, days):
    if current <= 0 or previous <= 0 or days <= 0:
        return None
    return (
        (current / previous) ** (365.25 / days) - 1
    ) * 100
def calculate_returns(history, current_nav, current_date):
    points = []
    for item in history:
        try:
            date = parse_date(item["date"])
            nav = float(item["nav"])
            if nav > 0 and date <= current_date:
                points.append((date, nav))
        except (ValueError, KeyError, TypeError):
            continue
    if not points:
        return None
    points.sort(reverse=True)
    returns = []
    for years in (1, 3, 5, 10):
        target = current_date - datetime.timedelta(
            days=round(years * 365.25)
        )
        previous = next(
            (
                (date, nav)
                for date, nav in points
                if date <= target
            ),
            None
        )
        if previous is None:
            returns.append(None)
            continue
        previous_date, previous_nav = previous
        if (target - previous_date).days > 10:
            returns.append(None)
            continue
        result = annual_return(
            current_nav,
            previous_nav,
            (current_date - previous_date).days
        )
        returns.append(
            round(result, 5) if result is not None else None
        )
    first_date, first_nav = points[-1]
    if (current_date - first_date).days >= 365:
        result = annual_return(
            current_nav,
            first_nav,
            (current_date - first_date).days
        )
        returns.append(
            round(result, 5) if result is not None else None
        )
    else:
        returns.append(None)
    return returns
def main():
    print("Starting daily AMFI NAV refresh...")
    amfi = get_amfi_nav()
    if OUTPUT_FILE.exists():
        old = json.loads(
            OUTPUT_FILE.read_text(encoding="utf-8")
        )
    else:
        old = {}
    updates = dict(old.get("funds", {}))
    success = 0
    failed = []
    skipped = 0
    latest_dates = []
    with MAPPING_FILE.open(
        newline="",
        encoding="utf-8-sig"
    ) as file:
        mappings = list(csv.DictReader(file))
    for row in mappings:
        code = row.get(
            "mfapi_scheme_code", ""
        ).strip()
        verified = row.get(
            "verified_regular_growth", ""
        ).strip().lower()
        if not code or verified != "yes":
            skipped += 1
            continue
        key = (
            row["category"] + "|" + row["fund_name"]
        )
        try:
            scheme = amfi.get(code)
            if scheme is None:
                raise ValueError(
