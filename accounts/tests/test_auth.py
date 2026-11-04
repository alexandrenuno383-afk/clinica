"""JWT: login, refresh com rotação, logout, throttling, registo, /me/ e /me/password/."""

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from accounts.factories import UserFactory

pytestmark = pytest.mark.django_db

User = get_user_model()
PASSWORD = "pass1234"  # a da UserFactory
NOVA = "outra-password-longa-2026"


def _login(client, username, password=PASSWORD):
    return client.post(
        "/api/v1/auth/token/", {"username": username, "password": password}, format="json"
    )


def test_login_devolve_access_e_refresh():
    UserFactory(username="ana")
    r = _login(APIClient(), "ana")
    assert r.status_code == 200
    assert {"access", "refresh"} <= set(r.json())


def test_refresh_roda_e_o_antigo_fica_na_blacklist():
    UserFactory(username="rui")
    client = APIClient()
    refresh = _login(client, "rui").json()["refresh"]
    url = "/api/v1/auth/token/refresh/"
    r = client.post(url, {"refresh": refresh}, format="json")
    assert r.status_code == 200 and "refresh" in r.json()
    assert client.post(url, {"refresh": refresh}, format="json").status_code == 401


def test_logout_invalida_o_refresh():
    UserFactory(username="sofia")
    client = APIClient()
    refresh = _login(client, "sofia").json()["refresh"]
    assert (
        client.post("/api/v1/auth/logout/", {"refresh": refresh}, format="json").status_code == 200
    )
    r = client.post("/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json")
    assert r.status_code == 401


def test_login_com_throttling_da_429_a_11a_tentativa():
    client = APIClient()
    codigos = [_login(client, "ninguem", "errada").status_code for _ in range(11)]
    assert codigos[:10] == [401] * 10
    assert codigos[10] == 429


def test_pedido_sem_token_da_401_em_problem_json():
    r = APIClient().get("/api/v1/me/")
    assert r.status_code == 401
    assert r["Content-Type"] == "application/problem+json"


def test_me_devolve_o_utilizador_e_o_papel(actors, as_):
    body = as_(actors["veterinario"]).get("/api/v1/me/").json()
    assert set(body) == {"id", "username", "nome", "email", "papel", "groups"}
    assert body["papel"] == "veterinario" and body["groups"] == ["veterinarios"]


def test_me_patch_muda_nome_e_email(actors, as_):
    r = as_(actors["cliente"]).patch(
        "/api/v1/me/", {"nome": "Maria Silva Costa", "email": "maria@exemplo.pt"}, format="json"
    )
    assert r.status_code == 200
    user = User.objects.get(pk=actors["cliente"].pk)
    assert (user.first_name, user.last_name) == ("Maria", "Silva Costa")
    assert r.json()["nome"] == "Maria Silva Costa" and user.email == "maria@exemplo.pt"


def test_cliente_nao_consegue_mudar_o_proprio_papel(actors, as_):
    r = as_(actors["cliente"]).patch(
        "/api/v1/me/",
        {"papel": "gestor", "groups": ["gestores"], "is_staff": True, "is_superuser": True},
        format="json",
    )
    assert r.status_code == 200
    user = User.objects.get(pk=actors["cliente"].pk)
    assert r.json()["papel"] == "cliente"
    assert not user.groups.exists() and not user.is_staff and not user.is_superuser


def test_me_nao_aceita_put(actors, as_):
    assert as_(actors["cliente"]).put("/api/v1/me/", {}, format="json").status_code == 405


def test_mudar_password_pede_a_atual(actors, as_):
    api = as_(actors["cliente"])
    errada = {"password_atual": "errada", "password_nova": NOVA}
    r = api.post("/api/v1/me/password/", errada, format="json")
    assert r.status_code == 400 and "password_atual" in r.json()["errors"]
    certa = {"password_atual": PASSWORD, "password_nova": NOVA}
    assert api.post("/api/v1/me/password/", certa, format="json").status_code == 204
    assert _login(APIClient(), "cliente", NOVA).status_code == 200


def test_mudar_password_termina_as_outras_sessoes(actors):
    client = APIClient()
    tokens = _login(client, "cliente").json()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    body = {"password_atual": PASSWORD, "password_nova": NOVA}
    assert client.post("/api/v1/me/password/", body, format="json").status_code == 204
    r = client.post("/api/v1/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json")
    assert r.status_code == 401


def test_registo_cria_um_cliente_sem_grupos():
    body = {
        "username": "novo.cliente",
        "nome": "Novo Cliente",
        "email": "novo@exemplo.pt",
        "password": "uma-password-longa-2026",
    }
    r = APIClient().post("/api/v1/auth/registo/", body, format="json")
    assert r.status_code == 201
    assert r.json()["papel"] == "cliente" and "password" not in r.json()
    assert _login(APIClient(), "novo.cliente", "uma-password-longa-2026").status_code == 200


def test_registo_recusa_password_curta_e_ignora_grupos():
    body = {
        "username": "espertinho",
        "nome": "X",
        "email": "x@exemplo.pt",
        "password": "curta",
        "groups": ["gestores"],
    }
    r = APIClient().post("/api/v1/auth/registo/", body, format="json")
    assert r.status_code == 400
    assert "password" in r.json()["errors"]
    assert not User.objects.filter(username="espertinho").exists()


def test_registo_recusa_email_repetido(actors):
    actors["cliente"].email = "repetido@exemplo.pt"
    actors["cliente"].save()
    body = {
        "username": "outro",
        "nome": "Outro",
        "email": "REPETIDO@exemplo.pt",
        "password": "uma-password-longa-2026",
    }
    r = APIClient().post("/api/v1/auth/registo/", body, format="json")
    assert r.status_code == 400 and "email" in r.json()["errors"]
