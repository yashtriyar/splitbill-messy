# SplitBill

A group records who paid. The settlement says who pays whom, in rupees.

Amounts are rupee strings with two decimal places, such as `"100.00"`.

An expense is split equally across its participants, in the order they are listed. Divide the bill into whole rupees. Keep a count of how many leftover rupees each person has received on earlier expenses in the group. Assign each leftover rupee, one at a time, to the participant with the smallest count. Ties go to the earlier name in this expense's list. Update the count after assigning each rupee. Participants not listed on this expense do not count for it.

Any amount under ₹1 left after the whole-rupee split goes to the first listed participant and does not change their leftover-rupee count.

The payer is owed the full amount, then owes their own share like everyone else.

Example. Asha pays `"100.00"` for Dev, Rhea, and Asha, in that order. Nobody has received a leftover yet, so Dev receives the leftover rupee. Dev pays Asha `34.00`. Rhea pays Asha `33.00`.

Example. A second dinner costs `"100.00"` for Dev, Rhea, and Asha in that order. Dev already received a leftover rupee, so Rhea receives this one. Dev pays Asha `67.00`. Rhea pays Asha `67.00`.

The settlement is the net of all expenses, in the order they were recorded. Walk people who owe money in group order, then people who are owed money in group order. Each transfer is the smaller of their remaining balances. Move on when a person's balance is cleared. No one both pays and receives.

`POST /groups` with `name` and `participants` returns `201` and `{id, name, participants}`.

`POST /groups/{id}/expenses` with `payer`, `amount`, `description`, and optional `participants` returns `201`. Omitted participants means the whole group, in the group's order.

`GET /groups/{id}/settlement` returns `{transfers: [{from, to, amount}]}`.

A missing group is `404`. A bad amount, an unknown person, or an empty name is `400` or `422`, never `500`.

Names are stored as given, including apostrophes. `O'Brien` is a valid participant.

Paying only for yourself creates no transfer.

An expense that leaves out `participants` is split across every person in the group, in that order. A payer who is not in the group, a blank group name, or a blank participant is rejected with `400` or `422`.
