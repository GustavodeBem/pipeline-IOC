"""Transforma texto cru em um IOC validado e em forma canônica.

Sem isso, "HXXP://Evil[.]com/a" e "http://evil.com/a" virariam dois registros.
Nada aqui acessa a rede: um IOC é sempre tratado apenas como texto.
"""

import ipaddress
import re
from dataclasses import dataclass
from enum import StrEnum
from urllib.parse import urlsplit, urlunsplit

MAX_LENGTH = 8192
DEFAULT_PORTS = {"http": 80, "https": 443, "ftp": 21}
HASH_TYPES = {32: "md5", 40: "sha1", 64: "sha256"}

_HEX = re.compile(r"[0-9a-fA-F]+")
_DOMAIN_LABEL = re.compile(r"[a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?")


class IocType(StrEnum):
    URL = "url"
    DOMAIN = "domain"
    IPV4 = "ipv4"
    IPV6 = "ipv6"
    MD5 = "md5"
    SHA1 = "sha1"
    SHA256 = "sha256"


@dataclass(frozen=True)
class NormalizedIoc:
    type: IocType
    value: str


class InvalidIocError(ValueError):
    """O texto não é um IOC que saibamos tratar."""


def refang(text: str) -> str:
    """Desfaz o defang: hxxp://evil[.]com -> http://evil.com"""
    text = re.sub(r"^hxxp", "http", text, flags=re.IGNORECASE)
    text = re.sub(r"\[(?:\.|dot)\]", ".", text, flags=re.IGNORECASE)
    return text.replace("[:]", ":").replace("[://]", "://")


def defang(text: str) -> str:
    """Torna o IOC não clicável. Use sempre que for exibir um."""
    return re.sub(r"^http", "hxxp", text, flags=re.IGNORECASE).replace(".", "[.]")


def normalize(raw: str) -> NormalizedIoc:
    """Identifica o tipo, valida e padroniza. Lança InvalidIocError se não der."""
    text = refang(raw.strip())
    if not text or len(text) > MAX_LENGTH:
        raise InvalidIocError("vazio ou longo demais")
    if any(char.isspace() or not char.isprintable() for char in text):
        raise InvalidIocError("contém espaço ou caractere de controle")

    if "://" in text:
        return NormalizedIoc(IocType.URL, _normalize_url(text))
    if _HEX.fullmatch(text) and len(text) in HASH_TYPES:
        return NormalizedIoc(IocType(HASH_TYPES[len(text)]), text.lower())
    return _normalize_host(text)


def _normalize_host(host: str) -> NormalizedIoc:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return NormalizedIoc(IocType.DOMAIN, _normalize_domain(host))

    # Rejeita IPs privados, loopback etc. Se um feed trouxer 192.168.0.1 e isso
    # virar blocklist, você bloquearia a própria rede.
    if not ip.is_global or ip.is_multicast:
        raise InvalidIocError("IP não é público")
    return NormalizedIoc(IocType.IPV4 if ip.version == 4 else IocType.IPV6, str(ip))


def _normalize_domain(domain: str) -> str:
    domain = domain.lower().removesuffix(".")
    if not domain.isascii():
        try:
            domain = domain.encode("idna").decode("ascii")  # münchen.de -> xn--mnchen-3ya.de
        except UnicodeError as exc:
            raise InvalidIocError("domínio internacional inválido") from exc

    labels = domain.split(".")
    valid = (
        len(domain) <= 253
        and len(labels) >= 2
        and all(_DOMAIN_LABEL.fullmatch(label) for label in labels)
        and not labels[-1].isdigit()  # descarta IPs malformados, como 999.1.1.1
    )
    if not valid:
        raise InvalidIocError("não é URL, domínio, IP nem hash conhecido")
    return domain


def _normalize_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
    except ValueError as exc:
        raise InvalidIocError("URL malformada") from exc
    if parts.scheme not in DEFAULT_PORTS or not host:
        raise InvalidIocError("URL sem host ou com esquema não suportado")

    normalized_host = _normalize_host(host)
    netloc = normalized_host.value
    if normalized_host.type is IocType.IPV6:
        netloc = f"[{netloc}]"
    if port is not None and port != DEFAULT_PORTS[parts.scheme]:
        netloc = f"{netloc}:{port}"
    userinfo, separator, _ = parts.netloc.rpartition("@")
    netloc = f"{userinfo}{separator}{netloc}"

    # Caminho e query diferenciam maiúsculas, então ficam como estão. O fragmento
    # (#...) sai porque nunca é enviado ao servidor.
    return urlunsplit((parts.scheme, netloc, parts.path or "/", parts.query, ""))
