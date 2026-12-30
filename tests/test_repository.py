"""Testes contra um MySQL real, porque o upsert usa SQL específico do MySQL.

Só rodam com IOC_TEST_DB=1. Tudo acontece em uma transação desfeita no final,
então seus dados não são alterados.
"""

import os
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from ioc_pipeline.config import Settings
from ioc_pipeline.models import Ioc
from ioc_pipeline.normalizer import normalize
from ioc_pipeline.repository import save_iocs

pytestmark = pytest.mark.skipif(
    os.getenv("IOC_TEST_DB") != "1", reason="defina IOC_TEST_DB=1 com o MySQL no ar"
)

JAN_1, JAN_2, JAN_3, JAN_4 = (datetime(2026, 1, day, tzinfo=UTC) for day in range(1, 5))


@pytest.fixture
def session():
    with Session(create_engine(Settings().database_url)) as session:
        yield session
        session.rollback()


def test_save_is_idempotent_and_tracks_dates(session):
    ioc = normalize("http://teste-repositorio.example.com/'; DROP TABLE iocs;--".replace(" ", "%20"))

    assert save_iocs(session, [(ioc, JAN_2), (ioc, JAN_3)], JAN_3) == (1, 0)
    assert save_iocs(session, [(ioc, JAN_1)], JAN_4) == (0, 1)
    # Uma coleta antiga reprocessada não pode fazer last_seen andar para trás.
    assert save_iocs(session, [(ioc, JAN_2)], JAN_2) == (0, 1)

    row = session.scalars(select(Ioc).where(Ioc.value == ioc.value)).one()
    assert row.first_seen == JAN_1.replace(tzinfo=None)
    assert row.last_seen == JAN_4.replace(tzinfo=None)


def test_paths_differing_only_in_case_are_distinct(session):
    items = [(normalize(f"http://caso.example.com/{path}"), JAN_1) for path in ("a", "A")]
    assert save_iocs(session, items, JAN_1) == (2, 0)


def test_long_url_and_empty_batch(session):
    assert save_iocs(session, [(normalize("http://longa.example.com/" + "a" * 5000), JAN_1)], JAN_1) == (1, 0)
    assert save_iocs(session, [], JAN_1) == (0, 0)
