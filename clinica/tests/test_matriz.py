"""Matriz endpoint × papel: o mesmo pedido feito por cada papel, com o código esperado.

É a versão executável da matriz em docs/decisions.md. Cada membro acrescenta as
linhas dos seus recursos na sua secção de MATRIZ (para não mexerem nas mesmas linhas).

Cada linha: (método, url, papel → código). `url` pode ser uma função que recebe o
dicionário `actors` e devolve o URL (ex.: o detalhe de um objeto de outro cliente).
"""

import pytest

PAPEIS = ["anon", "cliente", "veterinario", "gestor"]


def _linha(metodo, url, anon, cliente, veterinario, gestor, corpo=None):
    esperado = dict(zip(PAPEIS, [anon, cliente, veterinario, gestor], strict=True))
    return pytest.param(metodo, url, esperado, corpo, id=f"{metodo.upper()} {url}")


MATRIZ = [
    # --- Comum (Bloco 0) ---
    _linha("get", "/api/v1/", 401, 200, 200, 200),
    # --- Tiago (T1, T2) ---
    # --- Nuno (N1, N2, N3) ---
]


def _casos():
    for param in MATRIZ:
        metodo, url, esperado, corpo = param.values
        for papel in PAPEIS:
            yield pytest.param(metodo, url, papel, esperado[papel], corpo, id=f"{param.id} {papel}")


@pytest.mark.parametrize("metodo,url,papel,codigo,corpo", list(_casos()))
def test_matriz(actors, as_, metodo, url, papel, codigo, corpo):
    if callable(url):
        url = url(actors)
    resposta = getattr(as_(actors[papel]), metodo)(url, corpo, format="json")
    assert resposta.status_code == codigo
