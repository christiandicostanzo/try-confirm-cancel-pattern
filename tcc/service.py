from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Account, TccTransaction, TransactionStatus


class InsufficientFundsError(Exception):
    pass


class TransactionNotFoundError(Exception):
    pass


class InvalidTransactionStateError(Exception):
    pass


class TransferService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def try_transfer(
        self, from_account_id: int, to_account_id: int, amount: Decimal
    ) -> TccTransaction:
        """Phase 1 — reserve funds.

        Freezes `amount` in the source account and records a TRYING transaction.
        The actual balances are not modified yet; funds are just put on hold.
        """
        if amount <= 0:
            raise ValueError("Transfer amount must be positive")

        from_account = self.session.execute(
            select(Account).where(Account.id == from_account_id).with_for_update()
        ).scalar_one_or_none()

        to_account = self.session.execute(
            select(Account).where(Account.id == to_account_id).with_for_update()
        ).scalar_one_or_none()

        if from_account is None:
            raise ValueError(f"Source account {from_account_id} not found")
        if to_account is None:
            raise ValueError(f"Target account {to_account_id} not found")

        if from_account.available_balance < amount:
            raise InsufficientFundsError(
                f"Insufficient funds in account {from_account_id}: "
                f"available={from_account.available_balance}, required={amount}"
            )

        from_account.frozen_amount += amount

        transaction = TccTransaction(
            from_account_id=from_account_id,
            to_account_id=to_account_id,
            amount=amount,
            status=TransactionStatus.TRYING,
        )
        self.session.add(transaction)
        self.session.flush()
        return transaction

    def confirm_transfer(self, transaction_id: int) -> TccTransaction:
        """Phase 2 — confirm the transfer.

        Deducts the frozen amount from the source balance and credits the target.
        Only valid for transactions in TRYING state.
        """
        transaction = self._get_transaction_for_update(transaction_id)
        self._assert_status(transaction, TransactionStatus.TRYING, "confirm")

        from_account = self.session.execute(
            select(Account).where(Account.id == transaction.from_account_id).with_for_update()
        ).scalar_one()

        to_account = self.session.execute(
            select(Account).where(Account.id == transaction.to_account_id).with_for_update()
        ).scalar_one()

        from_account.balance -= transaction.amount
        from_account.frozen_amount -= transaction.amount
        to_account.balance += transaction.amount

        transaction.status = TransactionStatus.CONFIRMED
        self.session.flush()
        return transaction

    def cancel_transfer(self, transaction_id: int) -> TccTransaction:
        """Phase 3 (cancel path) — release reserved funds.

        Unfreezes the amount in the source account. No money moves.
        Only valid for transactions in TRYING state.
        """
        transaction = self._get_transaction_for_update(transaction_id)
        self._assert_status(transaction, TransactionStatus.TRYING, "cancel")

        from_account = self.session.execute(
            select(Account).where(Account.id == transaction.from_account_id).with_for_update()
        ).scalar_one()

        from_account.frozen_amount -= transaction.amount

        transaction.status = TransactionStatus.CANCELLED
        self.session.flush()
        return transaction

    def _get_transaction_for_update(self, transaction_id: int) -> TccTransaction:
        transaction = self.session.execute(
            select(TccTransaction)
            .where(TccTransaction.id == transaction_id)
            .with_for_update()
        ).scalar_one_or_none()
        if transaction is None:
            raise TransactionNotFoundError(f"Transaction {transaction_id} not found")
        return transaction

    @staticmethod
    def _assert_status(
        transaction: TccTransaction,
        expected: TransactionStatus,
        operation: str,
    ) -> None:
        if transaction.status != expected:
            raise InvalidTransactionStateError(
                f"Cannot {operation} transaction {transaction.id}: "
                f"expected status {expected.value}, got {transaction.status.value}"
            )
