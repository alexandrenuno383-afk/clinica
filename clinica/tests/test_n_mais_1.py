"""Nenhuma lista faz N+1: com vários objetos na página, o número de queries não cresce.

Animais, consultas, registos clínicos e utilizadores têm o teste no seu ficheiro;
aqui ficam as restantes listas, mais a pesquisa nas que a acrescentámos.
"""

import pytest

from clinica.factories import (
    HorarioFactory,
    LinhaConsultaFactory,
    PagamentoFactory,
    ServicoFactory,
    VeterinarioFactory,
)
from clinica.models import Horario
from clinica.permissions import papel

pytestmark = pytest.mark.django_db

N = 5  # objetos por lista: com N+1 seriam ≥ N queries a mais


def _horarios():
    for dia in range(N):
        HorarioFactory(dia_semana=Horario.DiaSemana.values[dia])


LISTAS = {
    "/api/v1/veterinarios/": lambda: VeterinarioFactory.create_batch(N),
    "/api/v1/servicos/": lambda: ServicoFactory.create_batch(N),
    "/api/v1/pagamentos/": lambda: PagamentoFactory.create_batch(N),
    "/api/v1/horarios/": _horarios,
    "/api/v1/linhas-consulta/": lambda: LinhaConsultaFactory.create_batch(N),
}


@pytest.mark.parametrize("url", LISTAS)
def test_lista_sem_n_mais_1(actors, as_, django_assert_max_num_queries, url):
    LISTAS[url]()
    gestor = actors["gestor"]
    papel(gestor)  # o papel fica em cache, como num pedido real depois da autenticação
    client = as_(gestor)
    with django_assert_max_num_queries(3):  # COUNT + página (+ um prefetch, se houver)
        r = client.get(url)
    assert r.status_code == 200 and r.json()["count"] >= N


def test_pesquisa_de_pagamentos_pela_referencia(actors, as_):
    PagamentoFactory(referencia="CL-PROCURA")
    PagamentoFactory()
    r = as_(actors["gestor"]).get("/api/v1/pagamentos/", {"search": "PROCURA"})
    assert r.status_code == 200 and r.json()["count"] == 1


def test_pesquisa_de_horarios_pelo_nome_do_veterinario(actors, as_):
    HorarioFactory(veterinario=VeterinarioFactory(nome="Dr. Procurado"))
    HorarioFactory()
    r = as_(actors["gestor"]).get("/api/v1/horarios/", {"search": "Procurado"})
    assert r.status_code == 200 and r.json()["count"] == 1
