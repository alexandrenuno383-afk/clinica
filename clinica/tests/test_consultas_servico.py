"""Serviço das consultas: horário em hora de Lisboa e transação tudo-ou-nada."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from clinica.factories import AnimalFactory, ServicoFactory, VeterinarioFactory
from clinica.models import Consulta, LinhaConsulta
from clinica.services.consultas import criar_consulta, validar_inicio

LISBOA = ZoneInfo("Europe/Lisbon")
ANO = timezone.localdate().year + 1  # sempre no futuro
VERAO = (ANO, 7, 15)  # WEST, UTC+1
INVERNO = (ANO, 1, 15)  # WET, UTC+0


def _lisboa(dia, hora, minuto=0):
    return datetime(*dia, hora, minuto, tzinfo=LISBOA)


@pytest.mark.parametrize("dia", [VERAO, INVERNO], ids=["verao", "inverno"])
def test_nove_da_manha_em_lisboa_e_aceite(dia):
    validar_inicio(_lisboa(dia, 9, 0))
    validar_inicio(_lisboa(dia, 18, 30))  # último bloco


@pytest.mark.parametrize("dia", [VERAO, INVERNO], ids=["verao", "inverno"])
@pytest.mark.parametrize("hora,minuto", [(8, 30), (19, 0), (10, 15)])
def test_fora_de_horas_ou_fora_do_bloco_e_recusado(dia, hora, minuto):
    with pytest.raises(ValidationError) as erro:
        validar_inicio(_lisboa(dia, hora, minuto))
    assert "inicio" in erro.value.detail


def test_no_verao_a_regra_e_sobre_a_hora_local_e_nao_utc():
    # 08:00 UTC no verão são 09:00 em Lisboa → aceite;
    # 08:30 UTC no inverno são 08:30 em Lisboa → recusada
    validar_inicio(datetime(*VERAO, 8, 0, tzinfo=UTC))
    with pytest.raises(ValidationError):
        validar_inicio(datetime(*INVERNO, 8, 30, tzinfo=UTC))
    # 18:00 UTC no verão são 19:00 em Lisboa → já fora de horas
    with pytest.raises(ValidationError):
        validar_inicio(datetime(*VERAO, 18, 0, tzinfo=UTC))


@pytest.mark.django_db
def test_passado_e_recusado():
    with pytest.raises(ValidationError):
        validar_inicio(_lisboa((ANO - 2, 1, 15), 10))


@pytest.mark.django_db(transaction=True)
def test_uma_linha_invalida_nao_deixa_nada_criado():
    # transaction=True: o rollback é o verdadeiro (sem a transação que envolve cada teste)
    animal = AnimalFactory()
    ativo, inativo = ServicoFactory(), ServicoFactory(ativo=False)
    with pytest.raises(ValidationError) as erro:
        criar_consulta(
            user=animal.dono,
            animal=animal,
            veterinario=VeterinarioFactory(),
            inicio=_lisboa(VERAO, 10),
            linhas=[{"servico": ativo, "quantidade": 1}, {"servico": inativo, "quantidade": 1}],
        )
    assert erro.value.detail["linhas"][0] == {}
    assert "servico" in erro.value.detail["linhas"][1]
    assert Consulta.objects.count() == 0
    assert LinhaConsulta.objects.count() == 0


@pytest.mark.django_db
def test_preco_unitario_e_copiado_do_servico():
    animal = AnimalFactory()
    servico = ServicoFactory(preco="42.50")
    consulta = criar_consulta(
        user=animal.dono,
        animal=animal,
        veterinario=VeterinarioFactory(),
        inicio=_lisboa(VERAO, 11),
        linhas=[{"servico": servico, "quantidade": 2}],
    )
    assert str(consulta.linhas.get().preco_unitario) == "42.50"
