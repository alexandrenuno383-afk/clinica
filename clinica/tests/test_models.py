"""Domínio: as constraints vivem na base de dados, não só na API."""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.utils import timezone

from clinica.factories import (
    AnimalFactory,
    ConsultaFactory,
    LinhaConsultaFactory,
    PagamentoFactory,
    ServicoFactory,
    VeterinarioFactory,
)
from clinica.models import Consulta, Pagamento
from clinica.permissions import papel

pytestmark = pytest.mark.django_db


def test_factories_criam_um_grafo_valido():
    pagamento = PagamentoFactory()
    LinhaConsultaFactory(consulta=pagamento.consulta)
    assert pagamento.consulta.linhas.count() == 1
    assert papel(pagamento.consulta.veterinario.user) == "veterinario"


def test_animal_nao_pode_nascer_no_futuro():
    with pytest.raises(IntegrityError):
        AnimalFactory(data_nascimento=timezone.localdate() + timedelta(days=1))


def test_preco_do_servico_nao_pode_ser_negativo():
    with pytest.raises(IntegrityError):
        ServicoFactory(preco=Decimal("-1.00"))


def test_veterinario_nao_tem_duas_consultas_ativas_no_mesmo_horario():
    primeira = ConsultaFactory()
    with pytest.raises(IntegrityError), transaction.atomic():
        ConsultaFactory(veterinario=primeira.veterinario, inicio=primeira.inicio)


def test_consulta_cancelada_liberta_o_horario():
    # A UniqueConstraint é parcial: as canceladas não contam
    cancelada = ConsultaFactory(estado=Consulta.Estado.CANCELADA)
    nova = ConsultaFactory(veterinario=cancelada.veterinario, inicio=cancelada.inicio)
    assert nova.pk


def test_servico_nao_se_repete_na_mesma_consulta():
    linha = LinhaConsultaFactory()
    with pytest.raises(IntegrityError), transaction.atomic():
        LinhaConsultaFactory(consulta=linha.consulta, servico=linha.servico)


def test_quantidade_da_linha_tem_de_ser_positiva():
    with pytest.raises(IntegrityError):
        LinhaConsultaFactory(quantidade=0)


def test_pagamento_pago_exige_data_de_pagamento():
    with pytest.raises(IntegrityError):
        PagamentoFactory(estado=Pagamento.Estado.PAGO, pago_em=None)


def test_veterinario_com_consultas_nao_se_apaga():
    vet = ConsultaFactory().veterinario
    with pytest.raises(ProtectedError):
        vet.delete()


def test_veterinario_factory_cria_utilizador_no_grupo():
    vet = VeterinarioFactory()
    assert vet.user.groups.filter(name="veterinarios").exists()
