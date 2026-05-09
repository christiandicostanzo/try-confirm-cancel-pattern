from decimal import Decimal

from tcc.database import Base, SessionLocal, engine
from tcc.models import Account
from tcc.service import InsufficientFundsError, TransferService


def _print_state(label: str, alice: Account, bob: Account) -> None:
    print(f"  {label}")
    print(f"    Alice  balance={alice.balance:>10}  frozen={alice.frozen_amount:>10}  available={alice.available_balance:>10}")
    print(f"    Bob    balance={bob.balance:>10}  frozen={bob.frozen_amount:>10}  available={bob.available_balance:>10}")


def demo_confirm() -> None:
    print("\n=== Scenario 1: Try → Confirm ===")
    with SessionLocal() as session:
        alice = Account(name="Alice", balance=Decimal("1000.00"), frozen_amount=Decimal("0.00"))
        bob = Account(name="Bob", balance=Decimal("500.00"), frozen_amount=Decimal("0.00"))
        session.add_all([alice, bob])
        session.flush()

        service = TransferService(session)

        _print_state("Initial", alice, bob)

        txn = service.try_transfer(alice.id, bob.id, Decimal("200.00"))
        print(f"\n  [TRY]     transaction #{txn.id}  status={txn.status.value}")
        _print_state("After TRY", alice, bob)

        txn = service.confirm_transfer(txn.id)
        print(f"\n  [CONFIRM] transaction #{txn.id}  status={txn.status.value}")
        _print_state("After CONFIRM", alice, bob)

        session.commit()


def demo_cancel() -> None:
    print("\n=== Scenario 2: Try → Cancel ===")
    with SessionLocal() as session:
        alice = Account(name="Alice", balance=Decimal("1000.00"), frozen_amount=Decimal("0.00"))
        bob = Account(name="Bob", balance=Decimal("500.00"), frozen_amount=Decimal("0.00"))
        session.add_all([alice, bob])
        session.flush()

        service = TransferService(session)

        _print_state("Initial", alice, bob)

        txn = service.try_transfer(alice.id, bob.id, Decimal("300.00"))
        print(f"\n  [TRY]    transaction #{txn.id}  status={txn.status.value}")
        _print_state("After TRY", alice, bob)

        txn = service.cancel_transfer(txn.id)
        print(f"\n  [CANCEL] transaction #{txn.id}  status={txn.status.value}")
        _print_state("After CANCEL (funds fully restored)", alice, bob)

        session.commit()


def demo_insufficient_funds() -> None:
    print("\n=== Scenario 3: Try fails — insufficient funds ===")
    with SessionLocal() as session:
        alice = Account(name="Alice", balance=Decimal("100.00"), frozen_amount=Decimal("0.00"))
        bob = Account(name="Bob", balance=Decimal("500.00"), frozen_amount=Decimal("0.00"))
        session.add_all([alice, bob])
        session.flush()

        service = TransferService(session)

        _print_state("Initial", alice, bob)

        try:
            service.try_transfer(alice.id, bob.id, Decimal("500.00"))
        except InsufficientFundsError as exc:
            print(f"\n  [TRY failed] {exc}")
        _print_state("After failed TRY (no change)", alice, bob)

        session.rollback()


def main() -> None:
    Base.metadata.create_all(engine)

    demo_confirm()
    #demo_cancel()
    #demo_insufficient_funds()


if __name__ == "__main__":
    main()
