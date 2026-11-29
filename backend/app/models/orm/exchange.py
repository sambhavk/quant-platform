"""exchanges (S-7.0): the venue is a row, not a CHECK literal, so adding a
second exchange is an insert plus an adapter registration."""

from __future__ import annotations

from sqlalchemy import Boolean, CheckConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.orm.base import Base, IdentityMixin, TimestampMixin

CURRENCY_CODE_LENGTH = 3
MINIMUM_TRADING_DAYS_PER_YEAR = 200
MAXIMUM_TRADING_DAYS_PER_YEAR = 366


class Exchange(IdentityMixin, TimestampMixin, Base):
    __tablename__ = "exchanges"
    __table_args__ = (
        UniqueConstraint("key", name="exchanges_key_key"),
        CheckConstraint("key = upper(key)", name="key_upper"),
        CheckConstraint(
            f"trading_days_per_year BETWEEN {MINIMUM_TRADING_DAYS_PER_YEAR} "
            f"AND {MAXIMUM_TRADING_DAYS_PER_YEAR}",
            name="trading_days_per_year_range",
        ),
    )

    key: Mapped[str] = mapped_column(Text, nullable=False)
    label: Mapped[str] = mapped_column(Text, nullable=False)
    currency_code: Mapped[str] = mapped_column(String(CURRENCY_CODE_LENGTH), nullable=False)
    timezone_name: Mapped[str] = mapped_column(Text, nullable=False)
    trading_days_per_year: Mapped[int] = mapped_column(Integer, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
