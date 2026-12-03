from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_indicators():
    res = client.get("/indicators")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert "name" in data[0] or "code" in data[0]

def test_data():
    # ANC exists in DB, 202601 exists in DB
    res = client.get("/data", params={"indicator": "ANC", "period": "202601", "level": "district"})
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert "value" in data[0]

def test_data_national():
    res = client.get("/data", params={"indicator": "ANC", "period": "202601", "level": "national"})
    assert res.status_code == 200
    data = res.json()
    assert len(data) == 1
    assert data[0]["district"] == "National"

def test_data_bad_indicator():
    res = client.get("/data", params={"indicator": "NOTEXIST", "period": "202601"})
    assert res.status_code == 404

def test_data_bad_period():
    res = client.get("/data", params={"indicator": "ANC", "period": "2026-01"})
    assert res.status_code == 400

def test_data_bad_level():
    res = client.get("/data", params={"indicator": "ANC", "period": "202601", "level": "village"})
    assert res.status_code == 400

def test_completeness():
    res = client.get("/completeness", params={"period": "202601"})
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) > 0

def test_completeness_bad_period():
    res = client.get("/completeness", params={"period": "bad"})
    assert res.status_code == 400

def test_flag():
    payload = {
        "district": "Montserrado",
        "indicator": "ANC",
        "period": "202601",
        "reason": "Test flag - value looks too high"
    }
    res = client.post("/flag", json=payload)
    assert res.status_code == 201
    data = res.json()
    assert data["district"] == "Montserrado"
    assert "id" in data
    assert data["status"] == "flagged"

def test_flag_bad_indicator():
    payload = {
        "district": "Montserrado",
        "indicator": "XXX",
        "period": "202601",
        "reason": "test"
    }
    res = client.post("/flag", json=payload)
    assert res.status_code == 404