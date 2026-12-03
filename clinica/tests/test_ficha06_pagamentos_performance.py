"""Ficha 06 (Nuno) — a lista de pagamentos mantém as queries constantes."""

import pytest

from clinica.factories import PagamentoFactory

pytestmark = pytest.mark.django_db

URL = "/api/v1/pagamentos/"


def test_lista_de_pagamentos_tem_as_mesmas_queries_com_5_ou_20(
    actors, as_, django_assert_num_queries
):
    api = as_(actors["gestor"])
    PagamentoFactory.create_batch(5)
    api.get(URL)  # aquece: o papel (grupo) do gestor fica em cache no utilizador

    with django_assert_num_queries(2):  # COUNT + página, sem queries por pagamento
        resposta = api.get(URL)
    assert resposta.status_code == 200 and resposta.json()["count"] == 5

    PagamentoFactory.create_batch(15)
    with django_assert_num_queries(2):
        resposta = api.get(URL)
    assert resposta.status_code == 200 and resposta.json()["count"] == 20
    assert len(resposta.json()["results"]) == 20
