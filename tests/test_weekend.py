import os

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "weekend.db"))
    return TestClient(create_app())


def _group(client, participants):
    response = client.post(
        "/groups", json={"name": "Weekend", "participants": participants}
    )
    assert response.status_code == 201
    return response.json()["id"]


def _expense(client, group_id, payer, amount, participants):
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": payer,
            "amount": amount,
            "description": "bill",
            "participants": participants,
        },
    )
    assert response.status_code == 201


def _transfers(client, group_id):
    response = client.get(f"/groups/{group_id}/settlement")
    assert response.status_code == 200
    return response.json()["transfers"]


def test_one_dinner_assigns_leftover_to_earliest_name(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client, ["Dev", "Rhea", "Asha"])
    _expense(client, group_id, "Asha", "100.00", ["Dev", "Rhea", "Asha"])
    by_person = {item["from"]: item for item in _transfers(client, group_id)}
    assert by_person["Dev"]["amount"] == "34.00"
    assert by_person["Rhea"]["amount"] == "33.00"
    assert {item["to"] for item in _transfers(client, group_id)} == {"Asha"}


def test_multiple_leftovers_update_counts_after_each_rupee(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client, ["Dev", "Rhea", "Asha"])
    people = ["Dev", "Rhea", "Asha"]
    _expense(client, group_id, "Asha", "5.00", people)
    _expense(client, group_id, "Asha", "5.00", people)
    by_person = {item["from"]: item for item in _transfers(client, group_id)}
    assert by_person["Dev"]["amount"] == "4.00"
    assert by_person["Rhea"]["amount"] == "3.00"


def test_next_dinner_rotates_leftover_and_respects_ties(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client, ["Dev", "Rhea", "Asha"])
    people = ["Dev", "Rhea", "Asha"]
    _expense(client, group_id, "Asha", "100.00", people)
    _expense(client, group_id, "Asha", "100.00", people)
    by_person = {item["from"]: item for item in _transfers(client, group_id)}
    assert by_person["Dev"]["amount"] == "67.00"
    assert by_person["Rhea"]["amount"] == "67.00"


def test_paise_do_not_change_leftover_counts(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client, ["Dev", "Rhea", "Asha"])
    people = ["Dev", "Rhea", "Asha"]
    _expense(client, group_id, "Asha", "100.00", people)
    _expense(client, group_id, "Rhea", "10.50", ["Rhea", "Dev"])
    _expense(client, group_id, "Asha", "100.00", people)
    by_person = {item["from"]: item for item in _transfers(client, group_id)}
    assert by_person["Dev"]["amount"] == "72.00"
    assert by_person["Rhea"]["amount"] == "62.00"


def test_settlement_transfers_follow_group_order(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    members = ["Dev", "Rhea", "Asha", "Kabir"]
    group_id = _group(client, members)
    _expense(client, group_id, "Kabir", "200.00", ["Dev", "Rhea"])
    _expense(client, group_id, "Asha", "100.00", ["Dev", "Rhea"])
    assert _transfers(client, group_id) == [
        {"from": "Dev", "to": "Asha", "amount": "100.00"},
        {"from": "Dev", "to": "Kabir", "amount": "50.00"},
        {"from": "Rhea", "to": "Kabir", "amount": "150.00"},
    ]
