"""Ficha 06 — o middleware mede cada pedido e os logs têm campos com nome."""

import json
import logging

import pytest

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


def test_health_check_nao_fica_no_log(client, caplog):
    with caplog.at_level(logging.INFO, logger="clinica.request"):
        assert client.get("/api/health/").status_code == 200
    assert not [rec for rec in caplog.records if rec.name == "clinica.request"]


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
