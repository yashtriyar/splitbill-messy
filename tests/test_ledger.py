import pytest

from app import ledger


def test_unbalanced_allocation_is_detected(monkeypatch):
    monkeypatch.setattr(
        ledger,
        "_shares",
        lambda journal, total, people: [0 for _person in people],
    )
    expenses = [{"payer": "A", "amount": "10.00", "participants": ["A", "B"]}]
    with pytest.raises(RuntimeError, match="does not balance"):
        ledger.net_balances(expenses)
