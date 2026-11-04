"""/utilizadores/: só o gestor; desativar (409 se repetido); sem DELETE; sem N+1."""

import pytest
from django.contrib.auth.models import Group
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from clinica.permissions import GESTORES, papel

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize("ator,codigo", [("cliente", 403), ("veterinario", 403), ("gestor", 200)])
def test_so_o_gestor_lista_utilizadores(actors, as_, ator, codigo):
    assert as_(actors[ator]).get("/api/v1/utilizadores/").status_code == codigo


def test_lista_filtra_por_papel(actors, as_):
    r = as_(actors["gestor"]).get("/api/v1/utilizadores/?papel=veterinario")
    nomes = {u["username"] for u in r.json()["results"]}
    assert nomes == {"veterinario", "outro_veterinario"}


def test_lista_de_utilizadores_sem_n_mais_1(actors, as_, django_assert_max_num_queries):
    UserFactory.create_batch(25)
    papel(actors["gestor"])  # o papel de quem chama já está em cache (1 query por pedido)
    with django_assert_max_num_queries(3):  # count + utilizadores + grupos (prefetch)
        r = as_(actors["gestor"]).get("/api/v1/utilizadores/")
    assert r.status_code == 200 and len(r.json()["results"]) == 20


def test_gestor_desativa_e_a_repeticao_da_409(actors, as_):
    url = f"/api/v1/utilizadores/{actors['cliente'].pk}/desativar/"
    api = as_(actors["gestor"])
    r = api.post(url)
    assert r.status_code == 200 and r.json()["is_active"] is False
    assert api.post(url).status_code == 409


def test_conta_desativada_deixa_de_entrar(actors, as_):
    client = APIClient()
    body = {"username": "cliente", "password": "pass1234"}
    access = client.post("/api/v1/auth/token/", body, format="json").json()["access"]
    as_(actors["gestor"]).post(f"/api/v1/utilizadores/{actors['cliente'].pk}/desativar/")
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    assert client.get("/api/v1/me/").status_code == 401
    assert APIClient().post("/api/v1/auth/token/", body, format="json").status_code == 401


def test_gestor_nao_se_desativa_a_si_proprio(actors, as_):
    r = as_(actors["gestor"]).post(f"/api/v1/utilizadores/{actors['gestor'].pk}/desativar/")
    assert r.status_code == 409


def test_utilizadores_sem_delete(actors, as_):
    r = as_(actors["gestor"]).delete(f"/api/v1/utilizadores/{actors['cliente'].pk}/")
    assert r.status_code == 405


def test_promover_a_gestor_reflete_se_no_mesmo_objeto(actors, as_):
    # O as_ reutiliza o mesmo objeto user: sem invalidar a cache ficaria com o papel antigo
    cliente = actors["cliente"]
    assert as_(cliente).get("/api/v1/utilizadores/").status_code == 403
    cliente.groups.add(Group.objects.get_or_create(name=GESTORES)[0])
    assert as_(cliente).get("/api/v1/utilizadores/").status_code == 200
