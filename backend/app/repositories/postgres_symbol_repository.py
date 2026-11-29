"""SymbolRepository over Postgres (S-7.1).

Every statement is parameterized through SQLAlchemy, including the search
pattern, which is the SQL-injection control of S-14. A unique violation and a
foreign-key RESTRICT are translated into the domain errors of S-10.2 here,
because the constraint is the authority on both and a service cannot check
either without a race.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from sqlalchemy import Select, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.exceptions.symbol_exists_error import SymbolExistsError
from app.exceptions.symbol_in_use_error import SymbolInUseError
from app.exceptions.unknown_exchange_error import UnknownExchangeError
from app.exceptions.unknown_symbol_error import UnknownSymbolError
from app.models.api.symbol_record import SymbolRecord
from app.models.orm.exchange import Exchange
from app.models.orm.symbol import Symbol
from app.repositories.symbol_repository import SymbolRepository

UNIQUE_VIOLATION: Final = "23505"
SEARCH_PATTERN: Final = "%{term}%"

_SYMBOL_COLUMNS = (
    Symbol.id,
    Symbol.symbol,
    Symbol.vendor_symbol,
    Symbol.name,
    Exchange.key,
    Symbol.vendor_key,
    Symbol.instrument_kind,
    Symbol.listed_on,
    Symbol.is_active,
    Symbol.created_at,
)


class PostgresSymbolRepository(SymbolRepository):
    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    def create(self, record: SymbolRecord) -> SymbolRecord:
        with self._session_factory() as session:
            exchange_id = self._resolve_exchange_id(session, record.exchange_key)
            row = Symbol(
                symbol=record.symbol,
                vendor_symbol=record.vendor_symbol,
                name=record.name,
                exchange_id=exchange_id,
                vendor_key=record.vendor_key,
                instrument_kind=record.instrument_kind,
                listed_on=record.listed_on,
                is_active=record.is_active,
            )
            session.add(row)
            try:
                session.commit()
            except IntegrityError as error:
                session.rollback()
                raise SymbolExistsError(
                    details={
                        "symbol": record.symbol,
                        "exchange_key": record.exchange_key,
                        "constraint": str(getattr(error.orig, "diag", "")),
                    }
                ) from None
            return self.get(int(row.id))

    def get(self, symbol_id: int) -> SymbolRecord:
        statement = self._base_select().where(Symbol.id == symbol_id)
        with self._session_factory() as session:
            row = session.execute(statement).one_or_none()
        if row is None:
            raise UnknownSymbolError(details={"symbol_id": symbol_id})
        return self._to_record(row)

    def delete(self, symbol_id: int) -> None:
        with self._session_factory() as session:
            exists = session.execute(select(Symbol.id).where(Symbol.id == symbol_id)).one_or_none()
            if exists is None:
                raise UnknownSymbolError(details={"symbol_id": symbol_id})
            try:
                session.execute(delete(Symbol).where(Symbol.id == symbol_id))
                session.commit()
            except IntegrityError:
                session.rollback()
                raise SymbolInUseError(details={"symbol_id": symbol_id}) from None

    def list_symbols(
        self,
        limit: int,
        offset: int,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> tuple[SymbolRecord, ...]:
        statement = (
            self._filtered(self._base_select(), is_active, search)
            .order_by(Symbol.symbol)
            .limit(limit)
            .offset(offset)
        )
        with self._session_factory() as session:
            rows = session.execute(statement).all()
        return tuple(self._to_record(row) for row in rows)

    def count_symbols(self, is_active: bool | None = None, search: str | None = None) -> int:
        statement = self._filtered(
            select(func.count())
            .select_from(Symbol)
            .join(Exchange, Exchange.id == Symbol.exchange_id),
            is_active,
            search,
        )
        with self._session_factory() as session:
            return int(session.execute(statement).scalar_one())

    @staticmethod
    def _base_select() -> Select[*tuple[Any, ...]]:
        return select(*_SYMBOL_COLUMNS).join(Exchange, Exchange.id == Symbol.exchange_id)

    @staticmethod
    def _filtered(
        statement: Select[*tuple[Any, ...]], is_active: bool | None, search: str | None
    ) -> Select[*tuple[Any, ...]]:
        if is_active is not None:
            statement = statement.where(Symbol.is_active.is_(is_active))
        if search:
            pattern = SEARCH_PATTERN.format(term=search)
            statement = statement.where(Symbol.symbol.ilike(pattern) | Symbol.name.ilike(pattern))
        return statement

    @staticmethod
    def _resolve_exchange_id(session: Session, exchange_key: str) -> int:
        row = session.execute(select(Exchange.id).where(Exchange.key == exchange_key)).one_or_none()
        if row is None:
            raise UnknownExchangeError(details={"exchange_key": exchange_key})
        return int(row[0])

    @staticmethod
    def _to_record(row: Sequence[Any]) -> SymbolRecord:
        (
            symbol_id,
            symbol,
            vendor_symbol,
            name,
            exchange_key,
            vendor_key,
            instrument_kind,
            listed_on,
            is_active,
            created_at,
        ) = row
        return SymbolRecord(
            symbol=symbol,
            vendor_symbol=vendor_symbol,
            exchange_key=exchange_key,
            vendor_key=vendor_key,
            instrument_kind=instrument_kind,
            name=name,
            listed_on=listed_on,
            is_active=is_active,
            id=symbol_id,
            created_at=created_at,
        )
