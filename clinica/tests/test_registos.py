"""Registos clínicos (recurso extra do Tiago): lista, criação, regra 409 e autorização."""

from decimal import Decimal

import pytest
from django.db import IntegrityError

from clinica.factories import AnimalFactory, ConsultaFactory, RegistoClinicoFactory
from clinica.models import Consulta, RegistoClinico
from clinica.permissions import papel

pytestmark = pytest.mark.django_db

URL = "/api/v1/registos-clinicos/"


def _consulta(actors, estado=Consulta.Estado.REALIZADA, vet="veterinario"):
    return ConsultaFactory(
        animal=AnimalFactory(dono=actors["cliente"]),
        veterinario=actors[vet].veterinario,
        estado=estado,
    )


def _corpo(consulta, **extra):
    return {
        "consulta": consulta.pk,
        "diagnostico": "Otite externa",
        "tratamento": "Gotas auriculares 7 dias",
        "peso_kg": "8.30",
        **extra,
    }


# --- Lista -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "ator,esperado",
    [
        ("cliente", 2),
        ("outro_cliente", 0),
        ("veterinario", 1),
        ("outro_veterinario", 1),
        ("gestor", 3),
    ],
)
def test_lista_filtrada_por_papel(actors, as_, ator, esperado):
    RegistoClinicoFactory(consulta=_consulta(actors))  # cliente + veterinário
    RegistoClinicoFactory(consulta=_consulta(actors, vet="outro_veterinario"))  # cliente + outro
    RegistoClinicoFactory()  # de outro dono e outro veterinário
    r = as_(actors[ator]).get(URL)
    assert r.status_code == 200 and r.json()["count"] == esperado


def test_lista_filtra_por_animal_e_pesquisa_no_diagnostico(actors, as_):
    registo = RegistoClinicoFactory(consulta=_consulta(actors), diagnostico="Otite externa")
    RegistoClinicoFactory(consulta=_consulta(actors), diagnostico="Saudável")
    api = as_(actors["cliente"])
    assert api.get(f"{URL}?animal={registo.consulta.animal_id}").json()["count"] == 1
    assert api.get(f"{URL}?search=otite").json()["count"] == 1


def test_lista_sem_n_mais_1(actors, as_, django_assert_max_num_queries):
    RegistoClinicoFactory.create_batch(25)
    papel(actors["gestor"])
    with django_assert_max_num_queries(2):  # COUNT + registos (com os JOINs)
        r = as_(actors["gestor"]).get(URL)
    assert len(r.json()["results"]) == 20


# --- Criação e a regra de negócio -------------------------------------------------------


def test_veterinario_cria_registo_numa_consulta_realizada(actors, as_):
    consulta = _consulta(actors)
    r = as_(actors["veterinario"]).post(URL, _corpo(consulta, autor=999), format="json")
    assert r.status_code == 201, r.json()
    registo = RegistoClinico.objects.get(pk=r.json()["id"])
    # O autor vem do token, nunca do corpo
    assert registo.autor == actors["veterinario"].veterinario
    assert r.json()["animal"] == consulta.animal_id and r.json()["peso_kg"] == "8.30"


@pytest.mark.parametrize("estado", [Consulta.Estado.MARCADA, Consulta.Estado.CANCELADA])
def test_consulta_nao_realizada_da_409(actors, as_, estado):
    consulta = _consulta(actors, estado=estado)
    r = as_(actors["veterinario"]).post(URL, _corpo(consulta), format="json")
    assert r.status_code == 409
    assert not RegistoClinico.objects.exists()


def test_peso_tem_de_ser_positivo(actors, as_):
    r = as_(actors["veterinario"]).post(URL, _corpo(_consulta(actors), peso_kg="0"), format="json")
    assert r.status_code == 400 and "peso_kg" in r.json()["errors"]
    with pytest.raises(IntegrityError):  # e a base de dados também o garante
        RegistoClinicoFactory(peso_kg=Decimal("-1"))


def test_veterinario_corrige_o_seu_registo_mas_nao_muda_a_consulta(actors, as_):
    registo = RegistoClinicoFactory(consulta=_consulta(actors))
    outra = _consulta(actors)
    r = as_(actors["veterinario"]).patch(
        f"{URL}{registo.pk}/", {"tratamento": "Repouso", "consulta": outra.pk}, format="json"
    )
    assert r.status_code == 200
    registo.refresh_from_db()
    assert registo.tratamento == "Repouso" and registo.consulta_id != outra.pk


# --- Autorização por papel -------------------------------------------------------------


def test_outro_veterinario_da_404(actors, as_):
    registo = RegistoClinicoFactory(consulta=_consulta(actors))
    api = as_(actors["outro_veterinario"])
    assert api.get(f"{URL}{registo.pk}/").status_code == 404
    assert api.patch(f"{URL}{registo.pk}/", {"tratamento": "x"}, format="json").status_code == 404


def test_outro_veterinario_nao_escreve_em_consulta_alheia(actors, as_):
    r = as_(actors["outro_veterinario"]).post(URL, _corpo(_consulta(actors)), format="json")
    assert r.status_code == 400 and "consulta" in r.json()["errors"]


def test_dono_alheio_da_404(actors, as_):
    registo = RegistoClinicoFactory(consulta=_consulta(actors))
    assert as_(actors["outro_cliente"]).get(f"{URL}{registo.pk}/").status_code == 404


@pytest.mark.parametrize("ator", ["cliente", "gestor"])
def test_dono_e_gestor_nao_escrevem(actors, as_, ator):
    consulta = _consulta(actors)
    registo = RegistoClinicoFactory(consulta=consulta)
    api = as_(actors[ator])
    assert api.get(f"{URL}{registo.pk}/").status_code == 200  # leem
    assert api.post(URL, _corpo(consulta), format="json").status_code == 403
    assert api.patch(f"{URL}{registo.pk}/", {"tratamento": "x"}, format="json").status_code == 403


@pytest.mark.parametrize("ator", ["cliente", "veterinario", "gestor"])
def test_ninguem_apaga_registos(actors, as_, ator):
    registo = RegistoClinicoFactory(consulta=_consulta(actors))
    assert as_(actors[ator]).delete(f"{URL}{registo.pk}/").status_code == 405
    assert RegistoClinico.objects.filter(pk=registo.pk).exists()
