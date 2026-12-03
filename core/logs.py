"""Logs estruturados (Ficha 06; copiado de `aula-09/core/logs.py`) · structured logs.

PT: uma linha de JSON por evento, para o stdout. Em produção quem lê os logs é uma
máquina (Loki, Elasticsearch, CloudWatch): campos com nome pesquisam-se e agregam-se;
frases não. Sem dependências — o `logging` da biblioteca-padrão chega.
EN: one JSON line per event, to stdout. In production a machine reads the logs (Loki,
Elasticsearch, CloudWatch): named fields can be searched and aggregated; sentences
cannot. No dependencies — the standard library's `logging` is enough.
"""

import json
import logging
from datetime import UTC, datetime

# atributos que qualquer LogRecord tem · attributes every LogRecord carries
_STANDARD = set(logging.makeLogRecord({}).__dict__) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        event = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        # tudo o que veio em `extra={...}` passa a campo · whatever came in `extra` is a field
        for key, value in record.__dict__.items():
            if key not in _STANDARD and not key.startswith("_"):
                event[key] = value
        if record.exc_info:
            event["exception"] = self.formatException(record.exc_info)
        return json.dumps(event, default=str)


class TextFormatter(logging.Formatter):
    """Texto legível para desenvolvimento, com os campos de `extra` no fim (chave=valor).

    Acrescento ao código da referência: o formatter "text" da aula só mostrava a mensagem
    («request»), e em dev queremos ver logo a vista, o status e as queries.
    """

    def format(self, record: logging.LogRecord) -> str:
        line = super().format(record)
        fields = " ".join(
            f"{key}={value}"
            for key, value in record.__dict__.items()
            if key not in _STANDARD and not key.startswith("_")
        )
        return f"{line} {fields}" if fields else line
