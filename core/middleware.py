"""Uma linha por pedido: quanto demorou, quantas queries fez (Ficha 06 / Aula 09).

Adaptado de `aula-09/core/middleware.py` (soluções do professor), sem a parte do Prometheus:
o grupo escolheu a opção B (log estruturado), por isso não há histograma de métricas.

A pergunta «isto é lento?» responde-se com números. Este middleware mede cada pedido —
duração total, número de queries e tempo passado na base de dados — e:
  1. escreve uma linha de log estruturada (`core.logs.JsonFormatter` com LOG_JSON=true);
  2. devolve o cabeçalho `Server-Timing` (DevTools → Network → Timing mostra-o).
Funciona com `DEBUG=False`: usa `connection.execute_wrapper`, não `connection.queries`
(que só é preenchido com DEBUG=True).
"""

import logging
import uuid
from time import perf_counter

from django.db import connection

logger = logging.getLogger("clinica.request")

# ruído: o health check (chamado de poucos em poucos segundos) não interessa medir
SKIP = ("/api/health/",)


class QueryCounter:
    """Embrulha cada query desta ligação · wraps every query on this connection."""

    def __init__(self):
        self.count = 0
        self.seconds = 0.0

    def __call__(self, execute, sql, params, many, context):
        start = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            self.count += 1
            self.seconds += perf_counter() - start


class RequestLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(SKIP):
            return self.get_response(request)
        # o id vem do proxy se ele o mandar; senão nasce aqui · from the proxy, or born here
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        request.request_id = request_id
        counter = QueryCounter()
        start = perf_counter()
        with connection.execute_wrapper(counter):
            response = self.get_response(request)
        duration_ms = (perf_counter() - start) * 1000
        db_ms = counter.seconds * 1000
        match = request.resolver_match
        view = (match.view_name if match else None) or "unresolved"
        user = getattr(request, "user", None)
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": request.path,
                "view": view,
                "status": response.status_code,
                "duration_ms": round(duration_ms, 1),
                "db_queries": counter.count,
                "db_ms": round(db_ms, 1),
                # o id, nunca o email nem o nome: os logs não são sítio para dados pessoais
                # the id, never the email or the name: logs are no place for personal data
                "user_id": user.pk if user is not None and user.is_authenticated else None,
            },
        )
        response["X-Request-ID"] = request_id
        response["Server-Timing"] = (
            f'app;dur={duration_ms:.1f}, db;dur={db_ms:.1f};desc="{counter.count} queries"'
        )
        return response
