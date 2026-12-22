"""Settings de produção: o limite de login não se contorna com X-Forwarded-For (M3)."""

import importlib

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

LOGIN = "/api/v1/auth/token/"


@pytest.fixture
def prod(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "clinica.example")
    return importlib.import_module("config.settings.prod")


def test_xff_falsificado_nao_contorna_o_limite_de_login(prod, client, settings, db):
    settings.REST_FRAMEWORK = prod.REST_FRAMEWORK
    codigos = [
        client.post(
            LOGIN,
            {"username": "x", "password": "y"},
            # o atacante inventa o início; o Nginx acrescenta o IP real no fim
            headers={"X-Forwarded-For": f"10.0.0.{n}, 203.0.113.7"},
        ).status_code
        for n in range(11)
    ]
    assert codigos == [401] * 10 + [429]


def test_sem_redis_o_login_da_503_e_nao_500(client, db, monkeypatch):
    def sem_redis(*args, **kwargs):
        raise RedisConnectionError("recusada")

    monkeypatch.setattr("rest_framework.throttling.SimpleRateThrottle.cache.get", sem_redis)
    resposta = client.post(LOGIN, {"username": "x", "password": "y"})
    assert resposta.status_code == 503
    assert resposta["Content-Type"] == "application/problem+json"
