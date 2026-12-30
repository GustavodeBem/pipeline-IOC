"""Tabelas do banco. Mudou algo aqui? Gere uma migração com o Alembic."""

from datetime import datetime

from sqlalchemy import CHAR, BigInteger, DateTime, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Ioc(Base):
    __tablename__ = "iocs"
    __table_args__ = (UniqueConstraint("type", "value_hash", name="uq_iocs_type_value_hash"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    type: Mapped[str] = mapped_column(String(16))
    value: Mapped[str] = mapped_column(Text)
    # SHA-256 do valor. O MySQL limita o tamanho de um índice, e uma URL pode
    # passar do limite; o hash tem sempre 64 caracteres e garante a unicidade.
    value_hash: Mapped[str] = mapped_column(CHAR(64))
    # Datas sempre em UTC (o DATETIME do MySQL não guarda fuso horário).
    first_seen: Mapped[datetime] = mapped_column(DateTime)
    last_seen: Mapped[datetime] = mapped_column(DateTime, index=True)
