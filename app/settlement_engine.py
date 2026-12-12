from decimal import Decimal

from app.currency_utils import as_money, to_money


def balances_for(expenses, members):
    balances = {member: Decimal("0.00") for member in members}
    for expense in expenses:
        amount = to_money(expense["amount"])
        participants = expense["participants"] or list(members)
        whole_rupees = int(amount)
        base, remainder = divmod(whole_rupees, len(participants))
        balances[expense["payer"]] += amount
        for index, person in enumerate(participants):
            share = Decimal(base + (1 if index < remainder else 0))
            balances[person] -= share
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = sorted(
        ((-amount, name) for name, amount in balances.items() if amount < 0),
        key=lambda item: (-item[0], item[1]),
    )
    creditors = sorted(
        ((amount, name) for name, amount in balances.items() if amount > 0)
    )
    transfers = []
    i = 0
    j = 0
    while i < len(debtors) and j < len(creditors):
        owed, debtor = debtors[i]
        due, creditor = creditors[j]
        paid = min(owed, due)
        rendered = as_money(paid)
        if not isinstance(rendered, str):
            rendered = f"{rendered:.2f}"
        transfers.append({"from": debtor, "to": creditor, "amount": rendered})
        owed -= paid
        due -= paid
        debtors[i] = (owed, debtor)
        creditors[j] = (due, creditor)
        if owed <= 0:
            i += 1
        if due <= 0:
            j += 1
    return transfers
