"""Coletor do URLhaus (abuse.ch): URLs usadas para distribuir malware.

Documentação: https://urlhaus-api.abuse.ch/
"""

import logging
import time
from datetime import UTC, datetime
from typing import Any

import httpx

from .base import CollectorError, RawIoc

API_URL = "https://urlhaus-api.abuse.ch/v1/urls/recent/limit/{limit}/"
MAX_LIMIT = 1000
ATTEMPTS = 3

logger = logging.getLogger(__name__)


def fetch(auth_key: str, limit: int, client: httpx.Client | None = None) -> list[RawIoc]:
    """Baixa as URLs mais recentes. `client` permite simular a API nos testes."""
    if not auth_key:
        raise CollectorError("defina ABUSECH_AUTH_KEY no .env (https://auth.abuse.ch/)")

    # Sem timeout, um feed travado pararia o pipeline inteiro.
    client = client or httpx.Client(timeout=30)
    try:
        with client:
            response = _get_with_retry(client, API_URL.format(limit=limit), auth_key)
            response.raise_for_status()
            payload = response.json()
    except httpx.HTTPStatusError as exc:
        status = exc.response.status_code
        hint = " (confira ABUSECH_AUTH_KEY)" if status in (401, 403) else ""
        raise CollectorError(f"URLhaus respondeu HTTP {status}{hint}") from exc
    except httpx.HTTPError as exc:
        raise CollectorError(f"falha de rede ao acessar o URLhaus: {exc}") from exc
    except ValueError as exc:
        raise CollectorError("URLhaus não devolveu um JSON válido") from exc
    return parse(payload)


def _get_with_retry(client: httpx.Client, url: str, auth_key: str) -> httpx.Response:
    """Repete só falhas de rede. Um 401, por exemplo, falharia de novo igual."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return client.get(url, headers={"Auth-Key": auth_key})
        except httpx.TransportError as exc:
            if attempt == ATTEMPTS:
                raise
            logger.warning("tentativa %d de %d falhou: %s", attempt, ATTEMPTS, exc)
            time.sleep(attempt)
    raise AssertionError("inalcançável")


def parse(payload: Any) -> list[RawIoc]:
    """Converte a resposta da API. Um registro ruim é pulado, não derruba o lote."""
    if not isinstance(payload, dict):
        raise CollectorError("formato inesperado na resposta do URLhaus")
    status = payload.get("query_status")
    if status == "no_results":
        return []
    if status != "ok" or not isinstance(payload.get("urls"), list):
        raise CollectorError(f"URLhaus devolveu query_status={status!r}")

    items = []
    for entry in payload["urls"]:
        try:
            observed_at = datetime.strptime(
                entry["date_added"].removesuffix(" UTC"), "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=UTC)
            url = entry["url"]
            if not isinstance(url, str):
                raise TypeError("url não é texto")
        except (KeyError, TypeError, AttributeError, ValueError) as exc:
            logger.warning("registro do URLhaus ignorado: %r", exc)
            continue
        items.append(RawIoc(url, observed_at))
    return items
