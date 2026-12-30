"""Gravação de IOCs no MySQL."""

import hashlib
from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session

from .models import Ioc
from .normalizer import NormalizedIoc


def _to_db(moment: datetime) -> datetime:
    return moment.astimezone(UTC).replace(tzinfo=None, microsecond=0)


def save_iocs(
    session: Session, items: Iterable[tuple[NormalizedIoc, datetime]], collected_at: datetime
) -> tuple[int, int]:
    """Insere os IOCs novos e atualiza as datas dos já conhecidos.

    Rodar duas vezes com os mesmos dados não duplica nada (idempotência).
    Devolve (novos, já conhecidos).
    """
    rows: dict[tuple[str, str], dict] = {}
    for ioc, observed_at in items:
        value_hash = hashlib.sha256(ioc.value.encode()).hexdigest()
        first_seen = _to_db(observed_at)
        row = rows.setdefault(
            (ioc.type.value, value_hash),
            {
                "type": ioc.type.value,
                "value": ioc.value,
                "value_hash": value_hash,
                "first_seen": first_seen,
                "last_seen": _to_db(collected_at),
            },
        )
        row["first_seen"] = min(row["first_seen"], first_seen)
    if not rows:
        return 0, 0

    hashes = [value_hash for _, value_hash in rows]
    stored = session.execute(select(Ioc.type, Ioc.value_hash).where(Ioc.value_hash.in_(hashes)))
    known = sum((type_, value_hash) in rows for type_, value_hash in stored)

    # "Upsert": insere ou, se a chave única já existe, atualiza. O SQLAlchemy envia
    # os valores como parâmetros, então uma URL maliciosa não vira SQL injection.
    statement = insert(Ioc).values(list(rows.values()))
    statement = statement.on_duplicate_key_update(
        first_seen=func.least(Ioc.first_seen, statement.inserted.first_seen),
        last_seen=func.greatest(Ioc.last_seen, statement.inserted.last_seen),
    )
    session.execute(statement)
    return len(rows) - known, known
