import os
import sys
import sqlite3
import requests
from requests.auth import HTTPBasicAuth

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "hic.db")
SCHEMA_FILE = os.path.join(BASE_DIR, "schema.sql")

DHIS2_BASE = "https://play.im.dhis2.org/dev/api"
USERNAME = "admin"
PASSWORD = "district"

# Try these period sets in order - first one with data wins
PERIOD_SETS = [
    [f"2024{m:02d}" for m in range(1, 13)],
    [f"2023{m:02d}" for m in range(1, 13)],
    [f"2022{m:02d}" for m in range(1, 13)],
    ["LAST_12_MONTHS"],  # DHIS2 relative period - always has data if any exists
]

# Try these org levels in order
OU_LEVELS = ["LEVEL-2", "LEVEL-1", "LEVEL-3"]

session = requests.Session()
session.auth = HTTPBasicAuth(USERNAME, PASSWORD)
session.headers.update({"Accept": "application/json"})

def check_api():
    print(f"Trying {DHIS2_BASE} ...")
    try:
        r = session.get(f"{DHIS2_BASE}/me.json", timeout=20)
        print(f"  Status: {r.status_code}")
        if r.status_code != 200:
            print(f"ERROR: {r.text[:300]}")
            return False
        data = r.json()
        print(f"  Connected as: {data.get('name')} ({data.get('username')})")
        return True
    except Exception as e:
        print(f"ERROR: {e}")
        return False

def fetch_paginated(url, params=None):
    all_items = []
    page = 1
    params = dict(params or {})
    params.update({"paging": "true", "pageSize": 100})
    while True:
        params["page"] = page
        try:
            r = session.get(url, params=params, timeout=30)
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            print(f"ERROR fetching page {page}: {e}")
            break
        items = data.get("indicators") or data.get("dataElements") or []
        all_items.extend(items)
        pager = data.get("pager", {})
        page_count = pager.get("pageCount", 1)
        print(f"  Fetched page {page}/{page_count} - {len(items)} items")
        if page >= page_count:
            break
        page += 1
    return all_items

def find_indicators():
    print("\nSearching DHIS2 for 3 INDICATORS only...")
    all_inds = fetch_paginated(f"{DHIS2_BASE}/indicators.json", {"fields": "id,name,code"})
    print(f"  Total indicators: {len(all_inds)}")
    wanted = ["ANC 1", "ANC 3", "IPT", "Malaria", "Immunisation", "OPD", "Maternal"]
    found = []
    for kw in wanted:
        for it in all_inds:
            if kw.lower() in it.get("name", "").lower():
                if it["id"] not in [f["id"] for f in found]:
                    found.append({
                        "id": it["id"],
                        "name": it["name"],
                        "code": it.get("code", kw),
                        "programme_area": "Maternal" if "ANC" in it["name"] else "Malaria" if "Malaria" in it["name"] or "IPT" in it["name"] else "General"
                    })
                    print(f"  Found indicator: {it['name']} ({it['id']})")
                    break
        if len(found) >= 3:
            break
    return found[:3]

def try_analytics(indicator_ids, periods, ou_level):
    """One attempt: returns (rows, used_periods)"""
    dx = ";".join(indicator_ids)
    # For LAST_12_MONTHS, DHIS2 wants pe=LAST_12_MONTHS as single dimension
    if periods == ["LAST_12_MONTHS"]:
        pe_param = "LAST_12_MONTHS"
    else:
        pe_param = ";".join(periods)
    url = f"{DHIS2_BASE}/analytics.json"
    params = {
        "dimension": [f"dx:{dx}", f"pe:{pe_param}", f"ou:{ou_level}"],
        "displayProperty": "NAME",
        "skipMeta": "false",
    }
    try:
        r = session.get(url, params=params, timeout=60)
        if r.status_code != 200:
            print(f"    -> {ou_level} {periods[0]}... status {r.status_code}: {r.text[:300]}")
            return [], periods
        data = r.json()
    except Exception as e:
        print(f"    -> Error: {e}")
        return [], periods

    rows = data.get("rows", [])
    items = data.get("metaData", {}).get("items", {})
    # If we used LAST_12_MONTHS, expand actual periods from rows
    out = []
    actual_periods = set()
    for row in rows:
        # row = [dx, pe, ou, value]
        if len(row) < 4:
            continue
        dx_id, pe_val, ou_id, val = row[:4]
        district = items.get(ou_id, {}).get("name", ou_id) if isinstance(items.get(ou_id), dict) else ou_id
        try:
            value = float(val)
        except:
            continue
        out.append((district, dx_id, pe_val, value))
        actual_periods.add(pe_val)
    return out, sorted(list(actual_periods)) if actual_periods else periods

def fetch_analytics_smart(indicator_ids):
    print(f"\nFetching analytics - trying period sets + org levels until data found...")
    for periods in PERIOD_SETS:
        label = periods[0] if len(periods) > 1 else periods[0]
        print(f"  Trying periods starting {label}...")
        for ou in OU_LEVELS:
            print(f"    Trying ou={ou} ...")
            rows, used_periods = try_analytics(indicator_ids, periods, ou)
            print(f"      -> {len(rows)} rows")
            if rows:
                print(f"  SUCCESS: Found data with periods={used_periods[:3]}... ou={ou}")
                # If we used LAST_12_MONTHS, we need to keep actual periods for DB
                # Rows already have real YYYYMM periods
                return rows, used_periods, ou
    return [], [], None

def save_to_db(indicators, observations):
    print(f"\nSaving to {DB_FILE}...")
    conn = sqlite3.connect(DB_FILE)
    cur = conn.cursor()
    with open(SCHEMA_FILE) as f:
        cur.executescript(f.read())
    cur.execute("DELETE FROM observations")
    cur.execute("DELETE FROM indicators")
    cur.execute("DELETE FROM completeness")
    for ind in indicators:
        cur.execute("INSERT OR REPLACE INTO indicators (id, name, code, programme_area) VALUES (?, ?, ?, ?)",
                    (ind["id"], ind["name"], ind["code"], ind["programme_area"]))
    for district, ind_id, period, value in observations:
        cur.execute("INSERT OR REPLACE INTO observations (district, indicator_id, period, value) VALUES (?, ?, ?, ?)",
                    (district, ind_id, period, value))
    cur.execute("""
        INSERT INTO completeness (district, period, reported, expected, completeness_pct)
        SELECT district, period, COUNT(*), 3, COUNT(*) * 100.0 / 3
        FROM observations GROUP BY district, period
    """)
    conn.commit()
    print(f"  Indicators: {cur.execute('SELECT COUNT(*) FROM indicators').fetchone()[0]}")
    print(f"  Observations: {cur.execute('SELECT COUNT(*) FROM observations').fetchone()[0]}")
    print(f"  Completeness rows: {cur.execute('SELECT COUNT(*) FROM completeness').fetchone()[0]}")
    # Show sample
    print("\n  Sample rows:")
    for row in cur.execute("SELECT district, indicator_id, period, value FROM observations LIMIT 5"):
        print(f"    {row}")
    conn.close()
    print("Done! Data loaded.")

def main():
    print("=== HIC Liberia - Task 1: DHIS2 Extraction ===")
    if not check_api():
        sys.exit(1)
    indicators = find_indicators()
    print(f"\nUsing {len(indicators)} indicators:")
    for ind in indicators:
        print(f"  - {ind['name']} [{ind['id']}]")
    observations, used_periods, ou = fetch_analytics_smart([i["id"] for i in indicators])
    if not observations:
        print("ERROR: Empty dataset - no periods/levels returned data.")
        print("Tip: Try different indicators - these 3 may have no data in dev demo.")
        sys.exit(1)
    print(f"\nData found for periods: {used_periods} | level: {ou}")
    save_to_db(indicators, observations)
    print("\nRun: python extract.py -> Done")

if __name__ == "__main__":
    main()