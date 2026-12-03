from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import sqlite3
import os
import re

app = FastAPI(title="HIC Liberia API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Find hic.db wherever it is - works no matter where you run from
CANDIDATES = [
    os.path.abspath(os.path.join(BASE_DIR, "..", "..", "task1", "hic.db")),
    os.path.abspath(os.path.join(BASE_DIR, "..", "task1", "hic.db")),
    os.path.abspath(os.path.join(BASE_DIR, "task1", "hic.db")),
    os.path.abspath(os.path.join(BASE_DIR, "hic.db")),
    os.path.abspath("task1/hic.db"),
    os.path.abspath("hic.db"),
]

def find_db():
    for p in CANDIDATES:
        if os.path.exists(p):
            return p
    return CANDIDATES[0]

DB_FILE = find_db()

class Flag(BaseModel):
    district: str
    indicator: str
    period: str
    reason: str

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def validate_period(period: str):
    if not re.match(r"^\d{6}$", period) or not 1 <= int(period[4:]) <= 12:
        raise HTTPException(
            status_code=400,
            detail="Invalid period. Use YYYYMM, e.g. 202401"
        )
    return period

@app.get("/")
def home():
    return {"message": "HIC Liberia API is running", "source": "Task 1 database", "db": DB_FILE}

@app.get("/indicators")
def get_indicators():
    conn = get_db()
    rows = conn.execute(
        "SELECT id, name, code, programme_area FROM indicators"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.get("/data")
def get_data(
    indicator: str = Query(...),
    period: str = Query(...),
    level: str = "district",
):
    validate_period(period)
    if level not in ("district", "national"):
        raise HTTPException(
            status_code=400,
            detail="Invalid level. Use 'district' or 'national'"
        )

    conn = get_db()
    # Match by name, code, or id - case-insensitive, exact or partial
    ind = conn.execute(
        """SELECT * FROM indicators
           WHERE lower(name)=? OR lower(code)=? OR lower(id)=?
           OR lower(name) LIKE ? OR lower(code) LIKE ?""",
        (
            indicator.lower(),
            indicator.lower(),
            indicator.lower(),
            f"%{indicator.lower()}%",
            f"%{indicator.lower()}%",
        ),
    ).fetchone()

    if not ind:
        conn.close()
        raise HTTPException(
            status_code=404, detail=f"Unknown indicator: {indicator}"
        )

    rows = conn.execute(
        """SELECT district, indicator_id, period, value
           FROM observations
           WHERE indicator_id=? AND period=?
           ORDER BY district""",
        (ind["id"], period),
    ).fetchall()
    conn.close()

    if not rows:
        return []  # Valid indicator + period, just no data - don't 404

    if level == "national":
        avg = round(sum(r["value"] for r in rows) / len(rows), 2)
        return [
            {
                "district": "National",
                "indicator_id": ind["id"],
                "indicator": ind["name"],
                "period": period,
                "value": avg,
                "districts_reporting": len(rows),
            }
        ]

    return [dict(r) for r in rows]

@app.get("/completeness")
def get_completeness(period: str = Query(...)):
    validate_period(period)
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM completeness WHERE period=? ORDER BY district",
        (period,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/flag", status_code=201)
def create_flag(flag: Flag):
    validate_period(flag.period)
    if not flag.district.strip() or not flag.reason.strip():
        raise HTTPException(
            status_code=400, detail="district and reason are required"
        )

    conn = get_db()
    conn.execute(
        """CREATE TABLE IF NOT EXISTS flags
        (id INTEGER PRIMARY KEY AUTOINCREMENT,
         district TEXT,
         indicator TEXT,
         period TEXT,
         reason TEXT,
         created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"""
    )
    cur = conn.execute(
        "INSERT INTO flags (district, indicator, period, reason) VALUES (?,?,?,?)",
        (flag.district, flag.indicator, flag.period, flag.reason),
    )
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return {
        "id": new_id,
        "district": flag.district,
        "indicator": flag.indicator,
        "period": flag.period,
        "reason": flag.reason,
        "status": "flagged",
    }