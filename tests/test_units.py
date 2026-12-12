import os
import sqlite3
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app import config
from app.currency_utils import as_money, round_rupees, to_float, to_money
from app.exceptions import swallow
from app.main import create_app
from app.models import expense_payload, group_payload, transfer_payload
from app.notifications import format_summary


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_config_defaults_and_environment(monkeypatch):
    monkeypatch.delenv("SPLITBILL_DB", raising=False)
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert config.database_path() == "splitbill.db"
    assert config.currency_label() == "Rs"
    monkeypatch.setenv("SPLITBILL_DB", "custom.db")
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert config.database_path() == "custom.db"
    assert config.currency_label() == "INR"


def test_currency_helpers():
    assert to_money("Rs 10") == Decimal("10.00")
    assert to_money("₹ 5.5") == Decimal("5.50")
    assert to_money(3) == Decimal("3.00")
    assert to_float("2.50") == 2.5
    assert round_rupees("7") == 7.0
    assert as_money(Decimal("4")) == "4.00"


@pytest.mark.parametrize(
    "bad", [True, None, [], "abc", "NaN", "Infinity", "0", "-1", "1.001", "1e400"]
)
def test_to_money_rejects_bad_values(bad):
    with pytest.raises(ValueError):
        to_money(bad)


def test_payload_builders():
    assert group_payload(1, "G", ("a",)) == {"id": 1, "name": "G", "participants": ["a"]}
    assert expense_payload(2, "a", "1.00", "d", ("a",))["participants"] == ["a"]
    assert transfer_payload("a", "b", "1.00") == {
        "from": "a", "to": "b", "amount": "1.00"
    }


def test_format_summary(monkeypatch):
    monkeypatch.delenv("CURRENCY", raising=False)
    assert format_summary("Trip", []) == "Trip is settled"
    transfers = [{"from": "Dev", "to": "Asha", "amount": "34.00"}]
    assert format_summary("Trip", transfers) == "Trip | Dev pays Asha Rs 34.00"


def test_error_wrapper_maps_expected_errors():
    def wrapped_error(error):
        @swallow
        def handler():
            raise error

        return handler()

    assert wrapped_error(LookupError()).status_code == 404
    assert wrapped_error(ValueError()).status_code == 422
    assert wrapped_error(TypeError()).status_code == 422
    assert wrapped_error(sqlite3.Error()).status_code == 500


def test_group_endpoints_validate_and_read_group(client):
    assert client.get("/groups/999").status_code == 404
    created = client.post("/groups", json={"name": "Trip", "participants": ["A", "B"]})
    group = created.json()
    assert client.get(f"/groups/{group['id']}").json() == group
    invalid_payloads = [
        {"participants": ["A"]},
        {"name": "Trip", "participants": []},
        {"name": "Trip", "participants": ["A", "A"]},
        {"name": "Trip", "participants": [1]},
    ]
    for payload in invalid_payloads:
        assert client.post("/groups", json=payload).status_code == 422


def test_expense_validation_errors(client):
    group = client.post("/groups", json={"name": "Trip", "participants": ["A", "B"]}).json()
    endpoint = f"/groups/{group['id']}/expenses"
    base = {"payer": "A", "amount": "10.00"}
    invalid_bodies = [
        {**base, "payer": 5},
        {**base, "payer": "  "},
        {**base, "description": 5},
        {**base, "participants": []},
        {**base, "participants": "A"},
        {**base, "participants": [5]},
        {**base, "participants": ["Z"]},
        {**base, "participants": ["A", "A"]},
    ]
    for body in invalid_bodies:
        assert client.post(endpoint, json=body).status_code == 422
    assert client.post("/groups/999/expenses", json=base).status_code == 404


def test_summary_endpoint(client):
    assert client.get("/groups/999/summary").status_code == 404
    group = client.post("/groups", json={"name": "Trip", "participants": ["A", "B"]}).json()
    group_id = group["id"]
    assert client.get(f"/groups/{group_id}/summary").json() == {"summary": "Trip is settled"}
    client.post(f"/groups/{group_id}/expenses", json={"payer": "A", "amount": "10.00"})
    summary = client.get(f"/groups/{group_id}/summary").json()["summary"]
    assert summary == "Trip | B pays A Rs 5.00"


def test_validation_helpers_reject_non_dict_bodies():
    from app.routes_expenses import _check_expense
    from app.routes_groups import _require_name

    with pytest.raises(ValueError):
        _check_expense([], ["A"])
    with pytest.raises(ValueError):
        _require_name([])


def test_demo_entrypoint_runs_and_prints_settlement(tmp_path, monkeypatch, capsys):
    import gc
    import runpy
    import tempfile

    original_factory = tempfile.NamedTemporaryFile
    database_files = []

    def make_temp_file(**kwargs):
        handle = original_factory(dir=tmp_path, **kwargs)
        database_files.append(handle.name)
        return handle

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", make_temp_file)
    runpy.run_module("app.demo", run_name="__main__")
    output = capsys.readouterr().out
    assert "Dev should owe ₹34.00" in output
    assert "Dev pays Asha ₹34.00" in output
    gc.collect()
    for database_file in database_files:
        os.unlink(database_file)
