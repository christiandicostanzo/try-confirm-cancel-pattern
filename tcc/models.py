import enum
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class TransactionStatus(str, enum.Enum):
    TRYING = "TRYING"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        CheckConstraint("balance >= 0", name="ck_accounts_balance_non_negative"),
        CheckConstraint("frozen_amount >= 0", name="ck_accounts_frozen_non_negative"),
        CheckConstraint("balance >= frozen_amount", name="ck_accounts_balance_covers_frozen"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))
    frozen_amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0"))

    @property
    def available_balance(self) -> Decimal:
        return self.balance - self.frozen_amount

    def __repr__(self) -> str:
        return (
            f"Account(id={self.id}, name={self.name!r}, "
            f"balance={self.balance}, frozen={self.frozen_amount}, "
            f"available={self.available_balance})"
        )


class TccTransaction(Base):
    __tablename__ = "tcc_transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_tcc_transactions_amount_positive"),
        CheckConstraint("from_account_id != to_account_id", name="ck_tcc_transactions_different_accounts"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    from_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    to_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    status: Mapped[TransactionStatus] = mapped_column(
        Enum(TransactionStatus), nullable=False, default=TransactionStatus.TRYING
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    from_account: Mapped["Account"] = relationship("Account", foreign_keys=[from_account_id])
    to_account: Mapped["Account"] = relationship("Account", foreign_keys=[to_account_id])

    def __repr__(self) -> str:
        return (
            f"TccTransaction(id={self.id}, from={self.from_account_id}, "
            f"to={self.to_account_id}, amount={self.amount}, status={self.status})"
        )
