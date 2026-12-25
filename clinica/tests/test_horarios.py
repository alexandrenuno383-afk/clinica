"""Regras de acesso, validação e utilização dos horários semanais."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time
from threading import Barrier
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from django.db import close_old_connections
from rest_framework.exceptions import ValidationError

from clinica.factories import AnimalFactory, HorarioFactory, ServicoFactory, VeterinarioFactory
from clinica.models import Horario
from clinica.services.horarios import criar_horario, veterinario_tem_horario
from clinica.views.horarios import HorarioPermission

HORARIOS = "/api/v1/horarios/"
LISBOA = ZoneInfo("Europe/Lisbon")


def test_lista_filtrada_por_papel(actors, as_):
    meu = HorarioFactory(veterinario=actors["veterinario"].veterinario)
    HorarioFactory(veterinario=actors["outro_veterinario"].veterinario, ativo=False)
    resposta_cliente = as_(actors["cliente"]).get(HORARIOS)
    resposta_vet = as_(actors["veterinario"]).get(HORARIOS)
    resposta_gestor = as_(actors["gestor"]).get(HORARIOS)
    assert resposta_cliente.data["count"] == 1
    assert [row["id"] for row in resposta_vet.data["results"]] == [meu.pk]
    assert resposta_gestor.data["count"] == 2


def test_veterinario_cria_o_seu_horario(actors, as_):
    resposta = as_(actors["veterinario"]).post(
        HORARIOS,
        {
            "veterinario": actors["outro_veterinario"].veterinario.pk,
            "dia_semana": 1,
            "hora_inicio": "09:00",
            "hora_fim": "12:00",
        },
        format="json",
    )
    assert resposta.status_code == 201, resposta.data
    assert Horario.objects.get(pk=resposta.data["id"]).veterinario_id == (
        actors["veterinario"].veterinario.pk
    )


def test_gestor_cria_horario_para_veterinario(actors, as_):
    resposta = as_(actors["gestor"]).post(
        HORARIOS,
        {
            "veterinario": actors["veterinario"].veterinario.pk,
            "dia_semana": 1,
            "hora_inicio": "09:00",
            "hora_fim": "12:00",
        },
        format="json",
    )
    assert resposta.status_code == 201, resposta.data
    assert Horario.objects.get(pk=resposta.data["id"]).veterinario_id == (
        actors["veterinario"].veterinario.pk
    )


def test_sobreposicao_da_400(actors, as_):
    HorarioFactory(
        veterinario=actors["veterinario"].veterinario,
        dia_semana=Horario.DiaSemana.SEGUNDA,
        hora_inicio=time(9),
        hora_fim=time(12),
    )
    resposta = as_(actors["veterinario"]).post(
        HORARIOS,
        {"dia_semana": 0, "hora_inicio": "11:00", "hora_fim": "13:00"},
        format="json",
    )
    assert resposta.status_code == 400
    assert "hora_inicio" in resposta.data["errors"]


@pytest.mark.django_db(transaction=True)
def test_criacoes_concorrentes_nao_gravam_janelas_sobrepostas():
    veterinario = VeterinarioFactory()
    barreira = Barrier(2)

    def criar(inicio, fim):
        close_old_connections()
        try:
            barreira.wait(timeout=5)
            criar_horario(
                veterinario=veterinario,
                dia_semana=Horario.DiaSemana.SEGUNDA,
                hora_inicio=inicio,
                hora_fim=fim,
                ativo=True,
            )
            return "criado"
        except ValidationError:
            return "sobreposição"
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=2) as pool:
        resultados = list(
            pool.map(lambda horas: criar(*horas), [(time(9), time(12)), (time(11), time(13))])
        )

    assert sorted(resultados) == ["criado", "sobreposição"]
    assert Horario.objects.filter(veterinario=veterinario, ativo=True).count() == 1


def test_veterinario_nao_edita_horario_de_outro(actors, as_):
    horario = HorarioFactory(veterinario=actors["outro_veterinario"].veterinario)
    resposta = as_(actors["veterinario"]).patch(
        f"{HORARIOS}{horario.pk}/", {"ativo": False}, format="json"
    )
    assert resposta.status_code == 404


def test_permissao_por_objeto_so_deixa_o_dono_ou_o_gestor_alterar(actors):
    # A API já dá 404 (o queryset esconde-o); aqui testa-se a 2.ª camada sozinha
    horario = HorarioFactory(veterinario=actors["outro_veterinario"].veterinario)
    permissao = HorarioPermission()

    def pode(ator, metodo="PATCH"):
        pedido = SimpleNamespace(method=metodo, user=actors[ator])
        return permissao.has_object_permission(pedido, None, horario)

    assert pode("outro_veterinario") and pode("gestor")
    assert not pode("veterinario") and not pode("cliente")
    assert pode("veterinario", "GET")


def test_cliente_nao_pode_criar_horario(actors, as_):
    resposta = as_(actors["cliente"]).post(
        HORARIOS,
        {"dia_semana": 1, "hora_inicio": "09:00", "hora_fim": "12:00"},
        format="json",
    )
    assert resposta.status_code == 403


def test_veterinario_perde_permissao_se_o_papel_for_revogado(actors, as_):
    user = actors["veterinario"]
    api = as_(user)
    assert api.get(HORARIOS).status_code == 200

    user.groups.remove(user.groups.get(name="veterinarios"))
    resposta = api.post(
        HORARIOS,
        {"dia_semana": 1, "hora_inicio": "09:00", "hora_fim": "12:00"},
        format="json",
    )

    assert resposta.status_code == 403


def test_sem_horarios_ativos_aplica_so_regra_geral(actors):
    inicio = datetime(2026, 11, 2, 10, 0, tzinfo=LISBOA)
    assert veterinario_tem_horario(actors["veterinario"].veterinario, inicio)


def test_horario_ativo_cobre_so_a_janela_e_o_dia_definidos(actors):
    vet = actors["veterinario"].veterinario
    HorarioFactory(
        veterinario=vet,
        dia_semana=Horario.DiaSemana.SEGUNDA,
        hora_inicio=time(9),
        hora_fim=time(17),
    )
    dentro = datetime(2026, 11, 2, 10, 0, tzinfo=LISBOA)
    no_fim = datetime(2026, 11, 2, 17, 0, tzinfo=LISBOA)
    outro_dia = datetime(2026, 11, 3, 10, 0, tzinfo=LISBOA)
    assert veterinario_tem_horario(vet, dentro)
    assert not veterinario_tem_horario(vet, no_fim)
    assert not veterinario_tem_horario(vet, outro_dia)


def test_o_bloco_de_30_min_tem_de_caber_na_janela(actors):
    vet = actors["veterinario"].veterinario
    HorarioFactory(veterinario=vet, hora_inicio=time(9), hora_fim=time(12, 15))
    assert veterinario_tem_horario(vet, datetime(2026, 11, 2, 11, 30, tzinfo=LISBOA))
    assert not veterinario_tem_horario(vet, datetime(2026, 11, 2, 12, 0, tzinfo=LISBOA))


def test_marcar_fora_do_horario_ativo_da_400(actors, as_):
    vet = actors["veterinario"].veterinario
    HorarioFactory(
        veterinario=vet,
        dia_semana=Horario.DiaSemana.SEGUNDA,
        hora_inicio=time(9),
        hora_fim=time(12),
    )
    animal = AnimalFactory(dono=actors["cliente"])
    servico = ServicoFactory()
    resposta = as_(actors["cliente"]).post(
        "/api/v1/consultas/",
        {
            "animal": animal.pk,
            "veterinario": vet.pk,
            "inicio": "2026-11-09T13:00:00+00:00",
            "linhas": [{"servico": servico.pk, "quantidade": 1}],
        },
        format="json",
    )
    assert resposta.status_code == 400
    assert "inicio" in resposta.data["errors"]
