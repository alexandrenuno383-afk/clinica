"""Matriz endpoint × papel: o mesmo pedido feito por cada papel, com o código esperado.

É a versão executável da matriz em docs/decisions.md. Cada membro acrescenta as
linhas dos seus recursos na sua secção de MATRIZ (para não mexerem nas mesmas linhas).

Cada linha: (método, url, papel → código). `url` pode ser uma função que recebe o
dicionário `actors` e devolve o URL (ex.: o detalhe de um objeto de outro cliente).
"""

import pytest

from clinica.factories import (
    AnimalFactory,
    ConsultaFactory,
    HorarioFactory,
    PagamentoFactory,
    RegistoClinicoFactory,
    ServicoFactory,
)

PAPEIS = ["anon", "cliente", "veterinario", "gestor"]


def _linha(metodo, url, anon, cliente, veterinario, gestor, corpo=None):
    esperado = dict(zip(PAPEIS, [anon, cliente, veterinario, gestor], strict=True))
    # Num url-função, o id do teste é o docstring da função (ex.: "/utilizadores/{cliente}/")
    nome = url.__doc__ if callable(url) else url
    return pytest.param(metodo, url, esperado, corpo, id=f"{metodo.upper()} {nome}")


def _utilizador_cliente(actors):
    """/utilizadores/{cliente}/"""
    return f"/api/v1/utilizadores/{actors['cliente'].pk}/"


def _desativar_outro_cliente(actors):
    """/utilizadores/{outro_cliente}/desativar/"""
    return f"/api/v1/utilizadores/{actors['outro_cliente'].pk}/desativar/"


def _consulta_do_cliente(actors):
    """/consultas/{do cliente, com o veterinario}/"""
    consulta = ConsultaFactory(
        animal=AnimalFactory(dono=actors["cliente"]), veterinario=actors["veterinario"].veterinario
    )
    return f"/api/v1/consultas/{consulta.pk}/"


def _realizar_consulta_do_cliente(actors):
    """/consultas/{do cliente, com o veterinario}/realizar/"""
    return _consulta_do_cliente(actors) + "realizar/"


def _registo_do_cliente(actors):
    """/registos-clinicos/{do cliente, escrito pelo veterinario}/"""
    consulta = ConsultaFactory(
        animal=AnimalFactory(dono=actors["cliente"]),
        veterinario=actors["veterinario"].veterinario,
        estado="realizada",
    )
    return f"/api/v1/registos-clinicos/{RegistoClinicoFactory(consulta=consulta).pk}/"


def _animal_do_outro_cliente(actors):
    """/animais/{do outro cliente}/"""
    animal = AnimalFactory(dono=actors["outro_cliente"])
    return f"/api/v1/animais/{animal.pk}/"


def _animal_da_consulta_do_veterinario(actors):
    """/animais/{das consultas do veterinario}/"""
    animal = AnimalFactory(dono=actors["cliente"])
    ConsultaFactory(animal=animal, veterinario=actors["veterinario"].veterinario)
    return f"/api/v1/animais/{animal.pk}/"


def _animal_do_cliente(actors):
    """/animais/{do cliente}/"""
    animal = AnimalFactory(dono=actors["cliente"])
    return f"/api/v1/animais/{animal.pk}/"


def _veterinario_da_lista(actors):
    """/veterinarios/{do ator}/"""
    return f"/api/v1/veterinarios/{actors['veterinario'].veterinario.pk}/"


def _servico_inativo(actors):
    """/servicos/{inativo}/"""
    servico = ServicoFactory(ativo=False)
    return f"/api/v1/servicos/{servico.pk}/"


def _pagamento_do_cliente(actors):
    """/pagamentos/{da consulta do cliente}/"""
    consulta = ConsultaFactory(
        animal=AnimalFactory(dono=actors["cliente"]),
        veterinario=actors["veterinario"].veterinario,
        estado="realizada",
    )
    return f"/api/v1/pagamentos/{PagamentoFactory(consulta=consulta).pk}/"


def _horario_do_outro_veterinario(actors):
    """/horarios/{de outro veterinario}/"""
    horario = HorarioFactory(veterinario=actors["outro_veterinario"].veterinario)
    return f"/api/v1/horarios/{horario.pk}/"


MATRIZ = [
    # --- Comum (Bloco 0) ---
    _linha("get", "/api/v1/", 401, 200, 200, 200),
    # --- Tiago: autenticação e contas (T1) ---
    _linha("get", "/api/v1/me/", 401, 200, 200, 200),
    _linha("put", "/api/v1/me/", 401, 405, 405, 405),
    _linha("post", "/api/v1/me/password/", 401, 400, 400, 400, corpo={}),
    _linha("get", "/api/v1/utilizadores/", 401, 403, 403, 200),
    _linha("get", _utilizador_cliente, 401, 403, 403, 200),
    _linha("delete", _utilizador_cliente, 401, 403, 403, 405),
    _linha("post", _desativar_outro_cliente, 401, 403, 403, 200),
    # --- Tiago: consultas (T2) ---
    _linha("get", "/api/v1/consultas/", 401, 200, 200, 200),
    _linha("post", "/api/v1/consultas/", 401, 400, 403, 400, corpo={}),
    _linha("get", _consulta_do_cliente, 401, 200, 200, 200),
    _linha("delete", _consulta_do_cliente, 401, 405, 405, 405),
    _linha("post", _realizar_consulta_do_cliente, 401, 403, 200, 200),
    _linha("get", "/api/v1/linhas-consulta/", 401, 200, 200, 200),
    _linha("post", "/api/v1/linhas-consulta/", 401, 405, 405, 405, corpo={}),
    # --- Tiago: registos clínicos (T4, recurso extra) ---
    _linha("get", "/api/v1/registos-clinicos/", 401, 200, 200, 200),
    _linha("post", "/api/v1/registos-clinicos/", 401, 403, 400, 403, corpo={}),
    _linha("get", _registo_do_cliente, 401, 200, 200, 200),
    _linha("patch", _registo_do_cliente, 401, 403, 200, 403, corpo={"tratamento": "Repouso"}),
    _linha("delete", _registo_do_cliente, 401, 405, 405, 405),
    # --- Nuno (N1, N2, N3) ---
    _linha("get", "/api/v1/animais/", 401, 200, 200, 200),
    _linha("post", "/api/v1/animais/", 401, 400, 403, 400, corpo={}),
    _linha("get", _animal_do_outro_cliente, 401, 404, 404, 200),
    _linha("get", _animal_da_consulta_do_veterinario, 401, 200, 200, 200),
    _linha("delete", _animal_do_cliente, 401, 204, 403, 204),
    # --- Nuno: veterinários e serviços (N2) ---
    _linha("get", "/api/v1/veterinarios/", 401, 200, 200, 200),
    _linha("post", "/api/v1/veterinarios/", 401, 403, 403, 400, corpo={}),
    _linha("get", _veterinario_da_lista, 401, 200, 200, 200),
    _linha("delete", _veterinario_da_lista, 401, 405, 405, 405),
    _linha("get", "/api/v1/servicos/", 401, 200, 200, 200),
    _linha("post", "/api/v1/servicos/", 401, 403, 403, 400, corpo={}),
    _linha("get", _servico_inativo, 401, 404, 404, 200),
    # --- Nuno: pagamentos (N3) ---
    _linha("get", "/api/v1/pagamentos/", 401, 200, 200, 200),
    _linha("post", "/api/v1/pagamentos/", 401, 405, 405, 405, corpo={}),
    _linha("get", _pagamento_do_cliente, 401, 200, 200, 200),
    _linha("post", lambda actors: _pagamento_do_cliente(actors) + "confirmar/", 401, 403, 403, 200),
    _linha("post", lambda actors: _pagamento_do_cliente(actors) + "cancelar/", 401, 200, 403, 200),
    # --- Nuno: horários (N5) ---
    _linha("get", "/api/v1/horarios/", 401, 200, 200, 200),
    _linha("post", "/api/v1/horarios/", 401, 403, 400, 400, corpo={}),
    _linha("patch", _horario_do_outro_veterinario, 401, 403, 404, 200, corpo={"ativo": False}),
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
