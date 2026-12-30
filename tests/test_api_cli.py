import pytest
from fastapi.testclient import TestClient

from mandiprices.api import create_app
from mandiprices.cli import main


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app())


def test_health(client):
    data = client.get("/health").json()
    assert data["status"] == "ok" and data["records"] == 4320
    assert "not live" in data["disclaimer"]


def test_crops(client):
    data = client.get("/crops").json()
    assert "wheat" in data["crops"] and "Lahore" in data["mandis"]


def test_latest(client):
    rows = client.get("/prices/latest").json()["prices"]
    assert len(rows) == 48
    wheat = client.get("/prices/latest", params={"crop": "wheat"}).json()
    assert len(wheat["prices"]) == 6
    assert client.get("/prices/latest",
                      params={"crop": "banana"}).status_code == 422


def test_summary(client):
    data = client.get("/prices/wheat/Bahawalpur/summary").json()
    assert data["crop"] == "wheat"
    assert set(data["unit_prices"]) == {"kg", "maund", "quintal", "ton"}
    assert client.get("/prices/wheat/Nowhere/summary").status_code == 404


def test_forecast_and_backtest(client):
    data = client.get("/prices/wheat/Bahawalpur/forecast",
                      params={"horizon": 5}).json()
    assert len(data["points"]) == 5
    score = client.get("/prices/wheat/Bahawalpur/backtest").json()
    assert score["mape_percent"] >= 0 and score["holdout"] == 7


def test_best_mandi(client):
    response = client.post("/best-mandi", json={
        "crop": "wheat",
        "distances_km": {"Bahawalpur": 18, "Multan": 95, "Lahore": 310},
        "quantity": 100})
    assert response.status_code == 200
    ranking = response.json()["ranking"]
    assert len(ranking) == 3
    nets = [float(r["net_price_per_maund"]) for r in ranking]
    assert nets == sorted(nets, reverse=True)
    assert client.post("/best-mandi", json={
        "crop": "wheat", "distances_km": {}}).status_code == 404


def test_alert_evaluate(client):
    data = client.post("/alerts/evaluate", json={
        "crop": "wheat", "mandi": "Bahawalpur", "direction": "above",
        "threshold": "1000"}).json()
    assert data["triggered"] is True
    bad = client.post("/alerts/evaluate", json={"crop": "wheat"})
    assert bad.status_code == 422


def test_message_endpoint(client):
    data = client.get("/prices/wheat/Bahawalpur/message",
                      params={"language": "roman_urdu"}).json()
    assert "Mandi rate update" in data["message"]
    assert client.get("/prices/wheat/Bahawalpur/message",
                      params={"language": "xx"}).status_code == 422


def test_add_price_and_duplicate():
    fresh = TestClient(create_app(seed=False))
    payload = {"crop": "wheat", "mandi": "Multan", "date": "2026-01-05",
               "min_price": "3900", "max_price": "4100",
               "modal_price": "4000"}
    assert fresh.post("/prices", json=payload).status_code == 201
    assert fresh.post("/prices", json=payload).status_code == 409
    bad = dict(payload, date="2026-01-06", modal_price="5000")
    assert fresh.post("/prices", json=bad).status_code == 422


def test_prices_csv(client):
    response = client.get("/prices.csv")
    assert response.status_code == 200
    assert response.text.startswith("crop,mandi,date")


@pytest.mark.parametrize("argv,needle", [
    (["demo"], "Latest synthetic sample prices"),
    (["latest", "--crop", "wheat"], "Bahawalpur"),
    (["trend", "--crop", "wheat", "--mandi", "Bahawalpur"], "trend_7d"),
    (["forecast", "--crop", "wheat", "--days", "3"], "Backtest MAPE"),
    (["best-mandi", "--crop", "wheat"], "net"),
    (["alerts", "--threshold", "1000"], "triggered"),
    (["summary", "--language", "roman_urdu"], "Mandi rate update"),
    (["summary", "--best-mandi"], "Best mandi"),
    (["convert", "--price", "4000"], "per kg"),
])
def test_cli_commands(argv, needle, capsys):
    assert main(argv) == 0
    assert needle in capsys.readouterr().out


def test_cli_export_import(tmp_path, capsys):
    output = tmp_path / "prices.csv"
    assert main(["export", "--output", str(output)]) == 0
    assert output.exists()
    assert main(["import", str(output)]) == 0
    assert "0 errors" in capsys.readouterr().out


def test_cli_import_bad_file(tmp_path, capsys):
    bad = tmp_path / "bad.csv"
    bad.write_text("crop,mandi\nwheat,Multan\n", encoding="utf-8")
    assert main(["import", str(bad)]) == 1


def test_cli_bad_crop(capsys):
    assert main(["latest", "--crop", "banana"]) == 1
    assert "Error" in capsys.readouterr().err
