"""O que todo coletor devolve, seja qual for o feed."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RawIoc:
    value: str
    observed_at: datetime  # quando a fonte registrou o IOC, em UTC


class CollectorError(RuntimeError):
    """O feed não respondeu ou respondeu algo inesperado."""
