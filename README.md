# Try-Confirm-Cancel Pattern

A Python implementation of the **Try-Confirm-Cancel (TCC)** distributed transaction pattern, demonstrated through a bank transfer between two accounts.

## What is TCC?

TCC is a pattern for achieving consistency across multiple resources (databases, services) without relying on a single distributed transaction. It splits every operation into three explicit phases:

| Phase | Description |
|---|---|
| **Try** | Reserve the resources needed. Validate preconditions and put funds on hold. Nothing is permanently changed yet. |
| **Confirm** | Finalize the reservation. Permanently apply the changes. Called only when all participants succeeded in the Try phase. |
| **Cancel** | Release the reservation. Roll back the hold as if the Try never happened. Called when any participant fails or when the operation is explicitly aborted. |

A transaction can only ever move forward — from `TRYING` to either `CONFIRMED` or `CANCELLED`. Attempting to confirm or cancel a transaction that is already in a final state raises an error.

```
              ┌─────────────┐
              │   TRYING    │
              └──────┬──────┘
           ┌─────────┴─────────┐
           ▼                   ▼
    ┌─────────────┐     ┌─────────────┐
    │  CONFIRMED  │     │  CANCELLED  │
    └─────────────┘     └─────────────┘
```

## Bank Transfer Scenario

The demo emulates a transfer of funds from Alice's account to Bob's account.

### Account model

Each account tracks two separate figures:

- `balance` — the settled balance (money that is actually there)
- `frozen_amount` — funds currently reserved by a pending TCC transaction

```
available_balance = balance - frozen_amount
```

A transfer can only proceed if the source account's `available_balance` covers the requested amount. The database enforces `balance >= frozen_amount >= 0` as check constraints, so the invariant holds even outside the application layer.

### Phase walkthrough

**Try** — Alice wants to send $200 to Bob:
- Check Alice has at least $200 available.
- Increment `alice.frozen_amount` by $200.
- Create a `TccTransaction` record with status `TRYING`.
- Alice's `balance` is unchanged; she cannot spend the frozen $200 on anything else.

**Confirm** — everything went well:
- Deduct $200 from `alice.balance` and release the freeze (`alice.frozen_amount -= 200`).
- Credit $200 to `bob.balance`.
- Set transaction status to `CONFIRMED`.

**Cancel** — something went wrong:
- Release the freeze (`alice.frozen_amount -= 200`). No money moves.
- Set transaction status to `CANCELLED`.

## Project Structure

```
try-confirm-cancel-pattern/
├── tcc/
│   ├── __init__.py
│   ├── database.py   # SQLAlchemy engine, SessionLocal, Base
│   ├── models.py     # Account and TccTransaction ORM models
│   └── service.py    # TransferService — try / confirm / cancel
├── main.py           # Demo scenarios
└── pyproject.toml
```

### Key files

- [tcc/models.py](tcc/models.py) — `Account`, `TccTransaction`, `TransactionStatus` enum
- [tcc/service.py](tcc/service.py) — `TransferService` with `try_transfer`, `confirm_transfer`, `cancel_transfer`
- [main.py](main.py) — runnable demo with three scenarios

## Requirements

- Python 3.13+
- PostgreSQL

## Setup

**1. Create the database**

```sql
CREATE DATABASE try_confirm_cancel_pattern;
```

**2. Install dependencies**

```bash
pip install -e .
```

**3. Configure the connection (optional)**

The default connection string is `postgresql://postgres:postgres@localhost:5432/try_confirm_cancel_pattern`. Override it with the `DATABASE_URL` environment variable:

```bash
export DATABASE_URL="postgresql://user:password@host:5432/try_confirm_cancel_pattern"
```

**4. Run**

```bash
python main.py
```

Tables are created automatically on first run via `Base.metadata.create_all(engine)`.

## Demo Scenarios

`main.py` contains three scenarios that can be enabled or commented out:

| Function | What it shows |
|---|---|
| `demo_confirm()` | Happy path — Try then Confirm. Funds move from Alice to Bob. |
| `demo_cancel()` | Cancel path — Try then Cancel. Funds are unfrozen; balances unchanged. |
| `demo_insufficient_funds()` | Try fails immediately because Alice does not have enough available balance. |

## Error Handling

`TransferService` raises typed exceptions for all failure cases:

| Exception | Raised when |
|---|---|
| `ValueError` | Amount is not positive, or an account ID does not exist. |
| `InsufficientFundsError` | Source account's available balance is less than the requested amount. |
| `TransactionNotFoundError` | The transaction ID passed to confirm/cancel does not exist. |
| `InvalidTransactionStateError` | Attempting to confirm or cancel a transaction that is not in `TRYING` state. |

## Concurrency Safety

All three phases use `SELECT … FOR UPDATE` to lock the relevant rows for the duration of the database transaction. This prevents double-spending when two concurrent transfers compete for the same source account funds.
