"""Ficha 06 (opção B) — o evento `consulta_marcada`: só depois do commit e sem dados pessoais."""

import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from clinica.factories import AnimalFactory, ServicoFactory, VeterinarioFactory
from clinica.services.consultas import criar_consulta
from core.logs import JsonFormatter

pytestmark = pytest.mark.django_db

INICIO = datetime(timezone.localdate().year + 1, 7, 15, 10, tzinfo=ZoneInfo("Europe/Lisbon"))


def _eventos(caplog):
    return [r for r in caplog.records if r.name == "clinica.eventos"]


def _marcar(animal, vet, servicos):
    return criar_consulta(
        user=animal.dono,
        animal=animal,
        veterinario=vet,
        inicio=INICIO,
        linhas=[{"servico": s, "quantidade": 1} for s in servicos],
    )


def test_consulta_marcada_sai_uma_vez_e_so_depois_do_commit(
    caplog, django_capture_on_commit_callbacks
):
    animal = AnimalFactory(nome="Bobi", dono__email="maria@example.com")
    vet = VeterinarioFactory()
    with caplog.at_level(logging.INFO, logger="clinica.eventos"):
        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            consulta = _marcar(animal, vet, [ServicoFactory()])
            assert _eventos(caplog) == []  # ainda não houve commit
        for callback in callbacks:
            callback()
    [evento] = _eventos(caplog)
    assert evento.getMessage() == "consulta_marcada"
    linha = json.loads(JsonFormatter().format(evento))
    campos = {k: linha[k] for k in ("consulta_id", "estado", "veterinario_id", "user_id")}
    assert campos == {
        "consulta_id": consulta.pk,
        "estado": "marcada",
        "veterinario_id": vet.pk,
        "user_id": animal.dono.pk,
    }
    # nada de dados pessoais: nem o nome do animal, nem o do dono, nem o email
    texto = json.dumps(linha)
    for pessoal in ("Bobi", "maria@example.com", animal.dono.username, vet.nome):
        assert pessoal not in texto


def test_consulta_recusada_nao_emite_evento(caplog, django_capture_on_commit_callbacks):
    animal = AnimalFactory()
    with caplog.at_level(logging.INFO, logger="clinica.eventos"):
        with django_capture_on_commit_callbacks(execute=True):
            with pytest.raises(ValidationError):
                _marcar(animal, VeterinarioFactory(), [ServicoFactory(ativo=False)])
    assert _eventos(caplog) == []
