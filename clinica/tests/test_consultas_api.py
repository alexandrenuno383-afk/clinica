"""API das consultas: criação com linhas, N+1, 409, ações de estado e permissões."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from clinica.factories import (
    AnimalFactory,
    ConsultaFactory,
    HorarioFactory,
    LinhaConsultaFactory,
    ServicoFactory,
    VeterinarioFactory,
    proximo_horario,
)
from clinica.models import Consulta
from clinica.permissions import papel

pytestmark = pytest.mark.django_db

URL = "/api/v1/consultas/"


def _corpo(animal, veterinario, inicio, linhas):
    return {
        "animal": animal.pk,
        "veterinario": veterinario.pk,
        "inicio": inicio.isoformat(),
        "motivo": "Vacinação",
        "linhas": [{"servico": s.pk, "quantidade": q} for s, q in linhas],
    }


@pytest.fixture
def cenario(actors):
    """Um animal do cliente, o perfil do veterinário e dois serviços."""
    return {
        "animal": AnimalFactory(dono=actors["cliente"]),
        "vet": actors["veterinario"].veterinario,
        "vacina": ServicoFactory(preco=Decimal("30.00")),
        "consulta": ServicoFactory(preco=Decimal("25.50")),
        "inicio": proximo_horario(10),
    }


def _consulta_de(actors, ator_vet="veterinario", **kwargs):
    """Uma consulta (por omissão: animal do cliente, com o veterinário indicado)."""
    kwargs.setdefault("animal", AnimalFactory(dono=actors["cliente"]))
    return ConsultaFactory(veterinario=actors[ator_vet].veterinario, **kwargs)


# --- Criação com linhas ---------------------------------------------------------------


def test_cliente_marca_consulta_com_linhas_e_total(actors, as_, cenario):
    c = cenario
    corpo = _corpo(c["animal"], c["vet"], c["inicio"], [(c["vacina"], 1), (c["consulta"], 2)])
    r = as_(actors["cliente"]).post(URL, corpo, format="json")
    assert r.status_code == 201, r.json()
    body = r.json()
    assert body["estado"] == "marcada" and len(body["linhas"]) == 2
    assert body["total"] == "81.00"  # 30.00 + 2 × 25.50, somado na base de dados
    assert body["linhas"][1]["preco_unitario"] == "25.50"


def test_preco_enviado_pelo_cliente_e_ignorado(actors, as_, cenario):
    c = cenario
    corpo = _corpo(c["animal"], c["vet"], c["inicio"], [(c["vacina"], 1)])
    corpo["linhas"][0]["preco_unitario"] = "0.01"
    r = as_(actors["cliente"]).post(URL, corpo, format="json")
    assert r.json()["linhas"][0]["preco_unitario"] == "30.00"


def test_linha_invalida_da_400_por_campo_e_nao_cria_nada(actors, as_, cenario):
    c = cenario
    inativo = ServicoFactory(ativo=False)
    corpo = _corpo(c["animal"], c["vet"], c["inicio"], [(c["vacina"], 1), (inativo, 1)])
    r = as_(actors["cliente"]).post(URL, corpo, format="json")
    assert r.status_code == 400
    assert r["Content-Type"] == "application/problem+json"
    assert "servico" in r.json()["errors"]["linhas"][1]
    assert Consulta.objects.count() == 0


def test_sem_linhas_da_400(actors, as_, cenario):
    c = cenario
    r = as_(actors["cliente"]).post(
        URL, _corpo(c["animal"], c["vet"], c["inicio"], []), format="json"
    )
    assert r.status_code == 400 and "linhas" in r.json()["errors"]


def test_cliente_nao_marca_para_animal_alheio(actors, as_, cenario):
    c = cenario
    alheio = AnimalFactory(dono=actors["outro_cliente"])
    r = as_(actors["cliente"]).post(
        URL, _corpo(alheio, c["vet"], c["inicio"], [(c["vacina"], 1)]), format="json"
    )
    assert r.status_code == 400 and "animal" in r.json()["errors"]


def test_animal_arquivado_da_400(actors, as_, cenario):
    c = cenario
    arquivado = AnimalFactory(dono=actors["cliente"], arquivado=True)
    r = as_(actors["cliente"]).post(
        URL, _corpo(arquivado, c["vet"], c["inicio"], [(c["vacina"], 1)]), format="json"
    )
    assert r.status_code == 400 and "animal" in r.json()["errors"]


def test_fora_de_horas_da_400_no_inicio(actors, as_, cenario):
    c = cenario
    cedo = timezone.localtime(c["inicio"]).replace(hour=8, minute=30)
    r = as_(actors["cliente"]).post(
        URL, _corpo(c["animal"], c["vet"], cedo, [(c["vacina"], 1)]), format="json"
    )
    assert r.status_code == 400 and "inicio" in r.json()["errors"]


def test_dois_clientes_no_mesmo_horario_so_um_e_aceite(actors, as_, cenario):
    c = cenario
    outro_animal = AnimalFactory(dono=actors["outro_cliente"])
    primeiro = as_(actors["cliente"]).post(
        URL, _corpo(c["animal"], c["vet"], c["inicio"], [(c["vacina"], 1)]), format="json"
    )
    segundo = as_(actors["outro_cliente"]).post(
        URL, _corpo(outro_animal, c["vet"], c["inicio"], [(c["vacina"], 1)]), format="json"
    )
    assert primeiro.status_code == 201
    assert segundo.status_code == 409
    assert segundo["Content-Type"] == "application/problem+json"
    assert Consulta.objects.count() == 1


def test_veterinario_nao_marca_consultas(actors, as_, cenario):
    c = cenario
    r = as_(actors["veterinario"]).post(
        URL, _corpo(c["animal"], c["vet"], c["inicio"], [(c["vacina"], 1)]), format="json"
    )
    assert r.status_code == 403


# --- Listas: filtro por papel e N+1 ---------------------------------------------------


def test_lista_de_consultas_sem_n_mais_1(actors, as_, django_assert_max_num_queries):
    for consulta in ConsultaFactory.create_batch(25):
        LinhaConsultaFactory.create_batch(3, consulta=consulta)
    papel(actors["gestor"])  # o papel de quem chama já está em cache (1 query por pedido)
    with django_assert_max_num_queries(3):  # COUNT + consultas (com total) + linhas
        r = as_(actors["gestor"]).get(URL)
    body = r.json()
    assert body["count"] == 25 and len(body["results"]) == 20
    assert all(len(c["linhas"]) == 3 and c["total"] == "75.00" for c in body["results"])


@pytest.mark.parametrize(
    "ator,esperado",
    [("cliente", 1), ("veterinario", 1), ("outro_veterinario", 1), ("gestor", 3)],
)
def test_cada_papel_so_ve_as_suas_consultas(actors, as_, ator, esperado):
    _consulta_de(actors)  # do cliente, com o veterinário
    _consulta_de(
        actors, ator_vet="outro_veterinario", animal=AnimalFactory(dono=actors["outro_cliente"])
    )
    ConsultaFactory()  # de outro cliente e outro veterinário
    assert as_(actors[ator]).get(URL).json()["count"] == esperado


def test_cliente_nao_ve_a_consulta_de_outro_cliente(actors, as_):
    alheia = ConsultaFactory()
    assert as_(actors["cliente"]).get(f"{URL}{alheia.pk}/").status_code == 404


def test_linhas_filtradas_por_papel(actors, as_):
    LinhaConsultaFactory(consulta=_consulta_de(actors))
    LinhaConsultaFactory()
    assert as_(actors["cliente"]).get("/api/v1/linhas-consulta/").json()["count"] == 1
    assert as_(actors["gestor"]).get("/api/v1/linhas-consulta/").json()["count"] == 2


# --- Ações de estado ------------------------------------------------------------------


def test_veterinario_da_consulta_consegue_realizar(actors, as_):
    consulta = _consulta_de(actors)
    r = as_(actors["veterinario"]).post(f"{URL}{consulta.pk}/realizar/")
    assert r.status_code == 200 and r.json()["estado"] == "realizada"


def test_realizar_duas_vezes_da_409(actors, as_):
    consulta = _consulta_de(actors)
    api = as_(actors["veterinario"])
    assert api.post(f"{URL}{consulta.pk}/realizar/").status_code == 200
    assert api.post(f"{URL}{consulta.pk}/realizar/").status_code == 409


def test_cliente_nao_consegue_realizar(actors, as_):
    consulta = _consulta_de(actors)
    assert as_(actors["cliente"]).post(f"{URL}{consulta.pk}/realizar/").status_code == 403
    consulta.refresh_from_db()
    assert consulta.estado == Consulta.Estado.MARCADA


@pytest.mark.parametrize(
    "metodo,sufixo,corpo",
    [
        ("get", "", None),
        ("patch", "", {"motivo": "x"}),
        ("post", "realizar/", None),
        ("post", "cancelar/", None),
    ],
)
def test_veterinario_nao_mexe_nas_consultas_de_outro(actors, as_, metodo, sufixo, corpo):
    alheia = _consulta_de(actors, ator_vet="outro_veterinario")
    r = getattr(as_(actors["veterinario"]), metodo)(
        f"{URL}{alheia.pk}/{sufixo}", corpo, format="json"
    )
    assert r.status_code == 404
    alheia.refresh_from_db()
    assert alheia.estado == Consulta.Estado.MARCADA and alheia.motivo != "x"


def test_dono_cancela_com_24h_e_repetir_da_409(actors, as_):
    consulta = _consulta_de(actors)  # daqui a vários dias
    api = as_(actors["cliente"])
    assert api.post(f"{URL}{consulta.pk}/cancelar/").json()["estado"] == "cancelada"
    assert api.post(f"{URL}{consulta.pk}/cancelar/").status_code == 409


def test_dono_cancelar_com_menos_de_24h_da_400(actors, as_):
    consulta = _consulta_de(actors, inicio=timezone.now() + timedelta(hours=3))
    r = as_(actors["cliente"]).post(f"{URL}{consulta.pk}/cancelar/")
    assert r.status_code == 400 and "inicio" in r.json()["errors"]
    # O veterinário da consulta pode cancelar em cima da hora
    assert as_(actors["veterinario"]).post(f"{URL}{consulta.pk}/cancelar/").status_code == 200


def test_cancelar_uma_realizada_da_409(actors, as_):
    consulta = _consulta_de(actors, estado=Consulta.Estado.REALIZADA)
    assert as_(actors["gestor"]).post(f"{URL}{consulta.pk}/cancelar/").status_code == 409


# --- Reagendar e mudar o veterinário --------------------------------------------------


def test_dono_reagenda_uma_consulta_marcada(actors, as_):
    consulta = _consulta_de(actors)
    novo = proximo_horario(30)
    r = as_(actors["cliente"]).patch(
        f"{URL}{consulta.pk}/", {"inicio": novo.isoformat()}, format="json"
    )
    assert r.status_code == 200
    consulta.refresh_from_db()
    assert consulta.inicio == novo


def test_dono_nao_reagenda_com_menos_de_24h(actors, as_):
    consulta = _consulta_de(actors, inicio=timezone.now() + timedelta(hours=3))
    r = as_(actors["cliente"]).patch(
        f"{URL}{consulta.pk}/", {"inicio": proximo_horario(30).isoformat()}, format="json"
    )
    assert r.status_code == 400


def _so_trabalha_noutro_dia(vet, inicio):
    """O veterinário passa a ter horário ativo só no dia a seguir ao de `inicio`."""
    HorarioFactory(veterinario=vet, dia_semana=(timezone.localtime(inicio).weekday() + 1) % 7)


def test_reagendar_para_fora_do_horario_do_veterinario_da_400(actors, as_):
    consulta = _consulta_de(actors)
    novo = proximo_horario(30)
    _so_trabalha_noutro_dia(consulta.veterinario, novo)
    r = as_(actors["cliente"]).patch(
        f"{URL}{consulta.pk}/", {"inicio": novo.isoformat()}, format="json"
    )
    assert r.status_code == 400 and "inicio" in r.json()["errors"]
    consulta.refresh_from_db()
    assert consulta.inicio != novo


def test_gestor_nao_atribui_a_veterinario_fora_do_horario(actors, as_):
    consulta = _consulta_de(actors)
    outro = actors["outro_veterinario"].veterinario
    _so_trabalha_noutro_dia(outro, consulta.inicio)
    r = as_(actors["gestor"]).patch(
        f"{URL}{consulta.pk}/", {"veterinario": outro.pk}, format="json"
    )
    assert r.status_code == 400
    consulta.refresh_from_db()
    assert consulta.veterinario == actors["veterinario"].veterinario


def test_estado_nao_muda_por_patch(actors, as_):
    consulta = _consulta_de(actors)
    as_(actors["cliente"]).patch(f"{URL}{consulta.pk}/", {"estado": "realizada"}, format="json")
    consulta.refresh_from_db()
    assert consulta.estado == Consulta.Estado.MARCADA


def test_so_o_gestor_muda_o_veterinario(actors, as_):
    consulta = _consulta_de(actors)
    outro = actors["outro_veterinario"].veterinario
    url = f"{URL}{consulta.pk}/"
    assert (
        as_(actors["cliente"]).patch(url, {"veterinario": outro.pk}, format="json").status_code
        == 403
    )
    r = as_(actors["gestor"]).patch(url, {"veterinario": outro.pk}, format="json")
    assert r.status_code == 200 and r.json()["veterinario"] == outro.pk


def test_gestor_nao_atribui_a_veterinario_inativo(actors, as_):
    consulta = _consulta_de(actors)
    inativo = VeterinarioFactory(ativo=False)
    r = as_(actors["gestor"]).patch(
        f"{URL}{consulta.pk}/", {"veterinario": inativo.pk}, format="json"
    )
    assert r.status_code == 400 and "veterinario" in r.json()["errors"]


def test_gestor_nao_atribui_a_veterinario_ocupado_nesse_horario(actors, as_):
    consulta = _consulta_de(actors)
    ocupado = ConsultaFactory(inicio=consulta.inicio).veterinario
    r = as_(actors["gestor"]).patch(
        f"{URL}{consulta.pk}/", {"veterinario": ocupado.pk}, format="json"
    )
    assert r.status_code == 409
    consulta.refresh_from_db()
    assert consulta.veterinario == actors["veterinario"].veterinario


# --- Métodos que não existem ----------------------------------------------------------


@pytest.mark.parametrize("ator", ["cliente", "gestor"])
def test_consultas_e_linhas_sem_delete(actors, as_, ator):
    linha = LinhaConsultaFactory(consulta=_consulta_de(actors))
    api = as_(actors[ator])
    assert api.delete(f"{URL}{linha.consulta.pk}/").status_code == 405
    assert api.delete(f"/api/v1/linhas-consulta/{linha.pk}/").status_code == 405
    assert api.post("/api/v1/linhas-consulta/", {}, format="json").status_code == 405
