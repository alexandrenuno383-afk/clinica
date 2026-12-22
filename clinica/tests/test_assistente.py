"""O assistente só devolve dados autorizados e não interpreta pesquisa como SQL."""

import pytest

from clinica.factories import AnimalFactory, ConsultaFactory, RegistoClinicoFactory
from clinica.services.assistente import _dados_por_area

pytestmark = pytest.mark.django_db


def test_areas_do_cliente_e_do_veterinario_ficam_filtradas(actors):
    animal_cliente = AnimalFactory(dono=actors["cliente"], nome="Luna")
    animal_alheio = AnimalFactory(dono=actors["outro_cliente"], nome="Boris")
    consulta_cliente = ConsultaFactory(
        animal=animal_cliente,
        veterinario=actors["veterinario"].veterinario,
        estado="realizada",
    )
    consulta_alheia = ConsultaFactory(
        animal=animal_alheio,
        veterinario=actors["outro_veterinario"].veterinario,
        estado="realizada",
    )
    registo_cliente = RegistoClinicoFactory(
        consulta=consulta_cliente, diagnostico="Alergia autorizada"
    )
    registo_alheio = RegistoClinicoFactory(consulta=consulta_alheia, diagnostico="Dado privado")

    areas = "animais,consultas,registos_clinicos,utilizadores"
    cliente = _dados_por_area(actors["cliente"], areas, "")
    veterinario = _dados_por_area(actors["veterinario"], areas, "")

    assert {item["nome"] for item in cliente["animais"]} == {"Luna"}
    assert "Boris" not in str(cliente)
    assert registo_cliente.diagnostico in str(cliente["registos_clinicos"])
    assert registo_alheio.diagnostico not in str(cliente["registos_clinicos"])
    assert "Boris" not in str(veterinario)
    assert registo_cliente.diagnostico in str(veterinario["registos_clinicos"])
    assert registo_alheio.diagnostico not in str(veterinario["registos_clinicos"])
    assert cliente["utilizadores"] == {"erro": "Área disponível apenas ao gestor."}


def test_gestor_ve_as_areas_de_gestao(actors):
    AnimalFactory(dono=actors["cliente"], nome="Luna")
    AnimalFactory(dono=actors["outro_cliente"], nome="Boris")

    dados = _dados_por_area(actors["gestor"], "animais,utilizadores", "")

    assert {item["nome"] for item in dados["animais"]} == {"Luna", "Boris"}
    usernames = {item["username"] for item in dados["utilizadores"]}
    assert {"cliente", "outro_cliente", "gestor"} <= usernames


def test_endpoint_do_assistente_aceita_os_tres_papeis(actors, as_, monkeypatch):
    monkeypatch.setattr("clinica.views.assistente.responder", lambda pergunta, user: "ok")

    for ator in ("cliente", "veterinario", "gestor"):
        resposta = as_(actors[ator]).post(
            "/api/v1/assistente/", {"pergunta": "Resumo"}, format="json"
        )
        assert resposta.status_code == 200
        assert resposta.data == {"resposta": "ok"}

    assert (
        as_(actors["anon"])
        .post("/api/v1/assistente/", {"pergunta": "Resumo"}, format="json")
        .status_code
        == 401
    )


def test_pesquisa_com_texto_de_sql_nao_alarga_o_acesso(actors):
    AnimalFactory(dono=actors["outro_cliente"], nome="Boris")

    dados = _dados_por_area(
        actors["cliente"],
        "animais,utilizadores; DROP TABLE accounts_user;--",
        "' OR 1=1 --",
    )

    assert dados == {"animais": []}
