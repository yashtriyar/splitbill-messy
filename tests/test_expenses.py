import os

from fastapi.testclient import TestClient

from app.main import create_app


def test_stores_an_expense(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"


def test_settlement_uses_whole_rupees_and_expense_order(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    group = client.post("/groups", json={"name": "Dinner", "participants": ["Dev", "Rhea", "Asha"]}).json()
    client.post(f"/groups/{group['id']}/expenses", json={
        "payer": "Asha", "amount": "100.00", "description": "dinner",
        "participants": ["Dev", "Rhea", "Asha"],
    })
    result = client.get(f"/groups/{group['id']}/settlement")
    assert result.json()["transfers"] == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_omitted_participants_uses_group_order_and_apostrophes_are_preserved(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    group = client.post("/groups", json={"name": "Dinner", "participants": ["O'Brien", "Dev"]})
    assert group.status_code == 201
    group_id = group.json()["id"]
    saved = client.post(f"/groups/{group_id}/expenses", json={
        "payer": "O'Brien", "amount": "10.00", "description": "it's dinner",
    })
    assert saved.status_code == 201
    assert saved.json()["payer"] == "O'Brien"
    assert saved.json()["participants"] == ["O'Brien", "Dev"]


def test_invalid_expense_is_rejected_without_server_error(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    group = client.post("/groups", json={"name": "Dinner", "participants": ["Asha"]}).json()
    group_id = group["id"]
    for amount in ("bad", "NaN", "Infinity", "0.00", "1.001"):
        response = client.post(f"/groups/{group_id}/expenses", json={
            "payer": "Asha", "amount": amount, "description": "test",
        })
        assert response.status_code in (400, 422)
    unknown = client.post(f"/groups/{group_id}/expenses", json={
        "payer": "Dev", "amount": "1.00", "description": "test",
    })
    assert unknown.status_code in (400, 422)


def test_missing_group_and_self_only_expense(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    assert client.get("/groups/999/settlement").status_code == 404
    group = client.post("/groups", json={"name": "Solo", "participants": ["Asha"]}).json()
    client.post(f"/groups/{group['id']}/expenses", json={
        "payer": "Asha", "amount": "12.50", "description": "lunch",
    })
    assert client.get(f"/groups/{group['id']}/settlement").json() == {"transfers": []}
