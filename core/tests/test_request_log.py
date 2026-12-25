"""Ficha 06 — o middleware mede cada pedido e os logs têm campos com nome."""

import json
import logging
from unittest.mock import patch

import pytest
from django.db import OperationalError

from core.logs import JsonFormatter, TextFormatter

pytestmark = pytest.mark.django_db


def test_cada_pedido_fica_no_log_com_duracao_e_queries(actors, as_, caplog):
    gestor = actors["gestor"]
    with caplog.at_level(logging.INFO, logger="clinica.request"):
        r = as_(gestor).get("/api/v1/consultas/")
    record = next(rec for rec in caplog.records if rec.name == "clinica.request")
    assert record.view == "consulta-list" and record.status == 200 and record.method == "GET"
    assert record.db_queries >= 1 and record.duration_ms >= record.db_ms >= 0
    # o id do utilizador, nunca o nome ou o email
    assert record.user_id == gestor.pk
    assert r["X-Request-ID"] == record.request_id
    assert f'desc="{record.db_queries} queries"' in r["Server-Timing"]


def test_health_check_fica_medido_no_log(client, caplog):
    with caplog.at_level(logging.INFO, logger="clinica.request"):
        resposta = client.get("/api/health/")
    [record] = [rec for rec in caplog.records if rec.name == "clinica.request"]
    assert resposta.status_code == 200
    assert record.healthcheck and record.status == 200
    assert record.db_queries >= 1 and record.duration_ms >= record.db_ms >= 0
    assert resposta["X-Request-ID"] == record.request_id
    assert f'desc="{record.db_queries} queries"' in resposta["Server-Timing"]


def test_health_check_indisponivel_fica_medido_no_log(client, caplog):
    with caplog.at_level(logging.INFO, logger="clinica.request"):
        with patch("core.views.connection.cursor", side_effect=OperationalError("db down")):
            resposta = client.get("/api/health/")
    [record] = [rec for rec in caplog.records if rec.name == "clinica.request"]
    assert resposta.status_code == 503
    assert record.healthcheck and record.status == 503
    assert record.db_queries == 0 and record.duration_ms >= record.db_ms >= 0
    assert f'desc="{record.db_queries} queries"' in resposta["Server-Timing"]


def _record():
    return logging.makeLogRecord(
        {"name": "clinica.request", "levelname": "INFO", "msg": "request", "status": 200}
    )


def test_linha_json_tem_campos_com_nome():
    event = json.loads(JsonFormatter().format(_record()))
    assert event["event"] == "request" and event["status"] == 200
    assert event["level"] == "INFO" and event["ts"].endswith("+00:00")


def test_linha_de_texto_mostra_os_campos_no_fim():
    line = TextFormatter(fmt="{levelname} {message}", style="{").format(_record())
    assert line == "INFO request status=200"
