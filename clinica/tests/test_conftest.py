"""As fixtures `actors` e `as_` que todos os testes de API usam."""

import pytest

from clinica.permissions import papel

PAPEIS = {
    "anon": None,
    "cliente": "cliente",
    "outro_cliente": "cliente",
    "veterinario": "veterinario",
    "outro_veterinario": "veterinario",
    "gestor": "gestor",
}


@pytest.mark.parametrize("ator,esperado", PAPEIS.items())
def test_cada_ator_tem_o_seu_papel(actors, ator, esperado):
    assert papel(actors[ator]) == esperado


def test_anonimo_recebe_401_e_autenticado_passa(actors, as_):
    # /api/v1/ é a raiz do router: fechada por omissão (IsAuthenticated)
    assert as_(None).get("/api/v1/").status_code == 401
    assert as_(actors["cliente"]).get("/api/v1/").status_code == 200
