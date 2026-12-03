"""Ficha 06 (Tiago) — o número de queries da lista de consultas é um contrato.

Um teste de performance que não depende do relógio: conta queries. Se alguém voltar a
pôr um campo que vai à base de dados por consulta (ou tirar o prefetch das linhas), o
número cresce com a página e o teste falha — antes de o utilizador dar por isso.
Com a forma de `aula-09/shop/tests/test_aula09_performance.py`: aquece, mede com 5,
cria mais 15 e exige exatamente as mesmas queries com 20.
"""

from decimal import Decimal

import pytest

from clinica.factories import ConsultaFactory, LinhaConsultaFactory, ServicoFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/consultas/"


def _consultas(n, servicos):
    for _ in range(n):
        consulta = ConsultaFactory()
        for servico in servicos:
            LinhaConsultaFactory(consulta=consulta, servico=servico, quantidade=2)


def test_lista_de_consultas_tem_as_mesmas_queries_com_5_ou_20(
    actors, as_, django_assert_num_queries
):
    servicos = [ServicoFactory(preco=Decimal("10.00")), ServicoFactory(preco=Decimal("2.50"))]
    api = as_(actors["gestor"])
    _consultas(5, servicos)
    api.get(URL)  # aquece: o papel (grupo) do gestor fica em cache no utilizador
    # 1 COUNT da paginação · 1 consultas (+animal, +veterinário, +total em subquery)
    # · 1 linhas da página (+serviço)
    with django_assert_num_queries(3):
        r = api.get(URL)
    assert r.status_code == 200 and len(r.json()["results"]) == 5
    _consultas(15, servicos)
    with django_assert_num_queries(3):
        body = api.get(URL).json()
    assert body["count"] == 20 and len(body["results"]) == 20
    # a subquery continua a dar o total certo: 2 × 10,00 + 2 × 2,50
    assert all(c["total"] == "25.00" and len(c["linhas"]) == 2 for c in body["results"])


def test_consulta_sem_linhas_tem_total_zero_e_ordenar_por_total_funciona(actors, as_):
    servico = ServicoFactory(preco=Decimal("7.00"))
    vazia = ConsultaFactory()
    LinhaConsultaFactory(consulta=ConsultaFactory(), servico=servico, quantidade=3)
    body = as_(actors["gestor"]).get(URL, {"ordering": "-total"}).json()
    assert [c["total"] for c in body["results"]] == ["21.00", "0.00"]
    assert body["results"][1]["id"] == vazia.pk
