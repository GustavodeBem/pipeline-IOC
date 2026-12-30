# pipeline-IOC

Pipeline em Python que coleta indicadores de comprometimento (IOCs) de feeds
públicos, normaliza e grava em MySQL. Projeto de estudo em cybersecurity.

```
URLhaus → collectors/urlhaus.py → normalizer.py → repository.py → MySQL
```

> ⚠️ As URLs coletadas são maliciosas de verdade. Nunca as abra. O pipeline as
> trata só como texto, e os logs as exibem com defang (`hxxp://site[.]com`).

## Como rodar

Requer Python 3.11+ e Docker.

1. `python3 -m venv .venv && source .venv/bin/activate`
2. `pip install -e '.[dev]'`
3. `cp .env.example .env`, troque a senha e preencha `ABUSECH_AUTH_KEY`
   (chave gratuita em <https://auth.abuse.ch/>)
4. `docker compose up -d --wait` sobe o MySQL
5. `alembic upgrade head` cria as tabelas
6. `ioc-pipeline --limit 100` faz a coleta

Sem chave ainda? Use os dados fictícios de exemplo:
`ioc-pipeline --from-file tests/fixtures/urlhaus_sample.json`

## Testes

- `pytest`: testes rápidos, sem banco nem internet
- `IOC_TEST_DB=1 pytest`: inclui os testes contra o MySQL

## Decisões

- **Unicidade pelo SHA-256 do valor:** URLs podem ser longas demais para um
  índice do MySQL, e o hash diferencia maiúsculas de minúsculas no caminho.
- **`first_seen` / `last_seen`:** data em que a fonte registrou o IOC / última
  coleta em que ele apareceu. Sempre em UTC.
- **IPs não públicos são rejeitados**, para nunca entrarem em uma blocklist.
- **Mudanças nas tabelas passam pelo Alembic:** altere `models.py` e rode
  `alembic revision --autogenerate -m "descrição"`.

## Roteiro

- [x] Fase 1: URLhaus → normalização → MySQL
- [ ] Fase 2: mais feeds (ThreatFox, Feodo Tracker), tabelas `sources` e `sightings`
- [ ] Fase 3: enriquecimento (AbuseIPDB, VirusTotal) e score
- [ ] Fase 4: API e exportação de blocklist
- [ ] Fase 5: dashboard
