import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from ioc_pipeline.collectors import urlhaus
from ioc_pipeline.collectors.base import CollectorError

SAMPLE = json.loads((Path(__file__).parent / "fixtures/urlhaus_sample.json").read_text())


def client_returning(response):
    return httpx.Client(transport=httpx.MockTransport(lambda request: response))


def test_fetch_sends_key_and_skips_broken_record():
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=SAMPLE)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    items = urlhaus.fetch("minha-chave", 5, client)

    assert requests[0].headers["Auth-Key"] == "minha-chave"
    assert requests[0].url.path == "/v1/urls/recent/limit/5/"
    assert len(items) == 4  # o quinto registro não tem data
    assert items[0].observed_at == datetime(2026, 1, 10, 12, tzinfo=UTC)


def test_no_results_is_not_an_error():
    assert urlhaus.parse({"query_status": "no_results"}) == []


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(403),
        httpx.Response(200, text="<html>manutenção</html>"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={"query_status": "erro"}),
    ],
)
def test_bad_responses_become_collector_error(response):
    with pytest.raises(CollectorError):
        urlhaus.fetch("chave", 5, client_returning(response))


def test_missing_key():
    with pytest.raises(CollectorError, match="ABUSECH_AUTH_KEY"):
        urlhaus.fetch("", 5)


@pytest.mark.parametrize(("failures", "recovers"), [(2, True), (3, False)])
def test_retries_network_failures(monkeypatch, failures, recovers):
    monkeypatch.setattr(urlhaus.time, "sleep", lambda seconds: None)
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) <= failures:
            raise httpx.ConnectError("sem conexão")
        return httpx.Response(200, json=SAMPLE)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    if recovers:
        assert len(urlhaus.fetch("chave", 5, client)) == 4
    else:
        with pytest.raises(CollectorError, match="falha de rede"):
            urlhaus.fetch("chave", 5, client)
    assert len(calls) == 3
