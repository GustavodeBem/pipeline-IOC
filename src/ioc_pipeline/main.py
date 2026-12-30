"""Ponto de entrada: coleta -> normalização -> MySQL."""

import argparse
import json
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from .collectors import urlhaus
from .collectors.base import CollectorError, RawIoc
from .config import Settings
from .normalizer import InvalidIocError, NormalizedIoc, defang, normalize
from .repository import save_iocs

logger = logging.getLogger("ioc_pipeline")


def normalize_all(raw_items: list[RawIoc]) -> list[tuple[NormalizedIoc, datetime]]:
    normalized = []
    for item in raw_items:
        try:
            normalized.append((normalize(item.value), item.observed_at))
        except InvalidIocError as exc:
            # %r escapa quebras de linha: um feed não consegue forjar linhas de log.
            logger.warning("IOC rejeitado (%s): %r", exc, defang(item.value[:200]))
    return normalized


def _limit(text: str) -> int:
    value = int(text)
    if not 1 <= value <= urlhaus.MAX_LIMIT:
        raise argparse.ArgumentTypeError(f"use um valor entre 1 e {urlhaus.MAX_LIMIT}")
    return value


def main() -> int:
    parser = argparse.ArgumentParser(description="Coleta IOCs do URLhaus e grava no MySQL.")
    parser.add_argument("--limit", type=_limit, default=100, help="quantas URLs buscar (1-1000)")
    parser.add_argument("--from-file", type=Path, help="lê um JSON local em vez de chamar a API")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    try:
        settings = Settings()
    except ValidationError as exc:
        fields = ", ".join(str(error["loc"][0]).upper() for error in exc.errors())
        logger.error("configuração ausente ou inválida no .env: %s", fields)
        return 1

    try:
        if args.from_file:
            raw_items = urlhaus.parse(json.loads(args.from_file.read_text(encoding="utf-8")))
        else:
            raw_items = urlhaus.fetch(settings.abusech_auth_key.get_secret_value(), args.limit)
    except (CollectorError, OSError, ValueError) as exc:
        logger.error("coleta falhou: %s", exc)
        return 1

    normalized = normalize_all(raw_items)
    try:
        # session.begin() confirma tudo no final ou desfaz tudo se houver erro.
        with Session(create_engine(settings.database_url)) as session, session.begin():
            new, known = save_iocs(session, normalized, datetime.now(UTC))
    except DBAPIError as exc:
        logger.error("erro no MySQL (está no ar? rodou 'alembic upgrade head'?): %s", exc.orig)
        return 1

    logger.info(
        "coletados=%d rejeitados=%d novos=%d conhecidos=%d",
        len(raw_items), len(raw_items) - len(normalized), new, known,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
