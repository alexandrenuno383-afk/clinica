"""Transições de pagamento e autorização da API."""

from decimal import Decimal

from django.utils import timezone

from clinica.factories import (
    AnimalFactory,
    ConsultaFactory,
    LinhaConsultaFactory,
    PagamentoFactory,
    ServicoFactory,
)
from clinica.models import Consulta, Pagamento

PAGAMENTOS = "/api/v1/pagamentos/"


def _consulta_realizada(actors, *, estado=Consulta.Estado.REALIZADA):
    consulta = ConsultaFactory(
        animal=AnimalFactory(dono=actors["cliente"]),
        veterinario=actors["veterinario"].veterinario,
        estado=estado,
    )
    servico = ServicoFactory(preco=Decimal("17.50"))
    LinhaConsultaFactory(consulta=consulta, servico=servico, quantidade=2)
    return consulta


def test_pagar_cria_valor_pendente_calculado_no_servidor(actors, as_):
    consulta = _consulta_realizada(actors)
    resposta = as_(actors["cliente"]).post(
        f"/api/v1/consultas/{consulta.pk}/pagar/",
        {"metodo": "mbway", "valor": "0.01", "estado": "pago"},
        format="json",
    )
    assert resposta.status_code == 201, resposta.data
    pagamento = Pagamento.objects.get(consulta=consulta)
    assert pagamento.valor == Decimal("35.00")
    assert pagamento.estado == Pagamento.Estado.PENDENTE


def test_pagar_duas_vezes_da_409(actors, as_):
    consulta = _consulta_realizada(actors)
    api = as_(actors["cliente"])
    url = f"/api/v1/consultas/{consulta.pk}/pagar/"
    assert api.post(url, {}, format="json").status_code == 201
    assert api.post(url, {}, format="json").status_code == 409


def test_pagar_depois_de_cancelado_reabre_com_total_e_dados_novos(actors, as_):
    consulta = _consulta_realizada(actors)
    pagamento = PagamentoFactory(
        consulta=consulta,
        valor=Decimal("10.00"),
        metodo=Pagamento.Metodo.MULTIBANCO,
        estado=Pagamento.Estado.CANCELADO,
    )
    referencia_anterior = pagamento.referencia

    resposta = as_(actors["cliente"]).post(
        f"/api/v1/consultas/{consulta.pk}/pagar/", {"metodo": "mbway"}, format="json"
    )

    pagamento.refresh_from_db()
    assert resposta.status_code == 201, resposta.data
    assert pagamento.valor == Decimal("35.00")
    assert pagamento.metodo == Pagamento.Metodo.MBWAY
    assert pagamento.referencia != referencia_anterior
    assert pagamento.estado == Pagamento.Estado.PENDENTE
    assert pagamento.pago_em is None
    assert pagamento.confirmado_por is None


def test_pagar_pagamento_pago_da_409(actors, as_):
    consulta = _consulta_realizada(actors)
    PagamentoFactory(
        consulta=consulta,
        estado=Pagamento.Estado.PAGO,
        pago_em=timezone.now(),
    )
    resposta = as_(actors["cliente"]).post(
        f"/api/v1/consultas/{consulta.pk}/pagar/", {}, format="json"
    )
    assert resposta.status_code == 409


def test_pagar_consulta_nao_realizada_da_409(actors, as_):
    consulta = _consulta_realizada(actors, estado=Consulta.Estado.MARCADA)
    resposta = as_(actors["cliente"]).post(
        f"/api/v1/consultas/{consulta.pk}/pagar/", {}, format="json"
    )
    assert resposta.status_code == 409


def test_cliente_nao_pode_confirmar_pagamento(actors, as_):
    pagamento = PagamentoFactory(consulta=_consulta_realizada(actors))
    resposta = as_(actors["cliente"]).post(f"{PAGAMENTOS}{pagamento.pk}/confirmar/")
    assert resposta.status_code == 403


def test_gestor_confirma_pagamento(actors, as_):
    pagamento = PagamentoFactory(consulta=_consulta_realizada(actors))
    resposta = as_(actors["gestor"]).post(f"{PAGAMENTOS}{pagamento.pk}/confirmar/")
    pagamento.refresh_from_db()
    assert resposta.status_code == 200
    assert pagamento.estado == Pagamento.Estado.PAGO
    assert pagamento.pago_em is not None and pagamento.confirmado_por == actors["gestor"]


def test_cliente_cancela_pagamento_pendente(actors, as_):
    pagamento = PagamentoFactory(consulta=_consulta_realizada(actors))
    resposta = as_(actors["cliente"]).post(f"{PAGAMENTOS}{pagamento.pk}/cancelar/")
    pagamento.refresh_from_db()
    assert resposta.status_code == 200
    assert pagamento.estado == Pagamento.Estado.CANCELADO


def test_gestor_cancela_pagamento_pendente_e_veterinario_nao(actors, as_):
    pagamento = PagamentoFactory(consulta=_consulta_realizada(actors))
    url = f"{PAGAMENTOS}{pagamento.pk}/cancelar/"
    assert as_(actors["veterinario"]).post(url).status_code == 403
    assert as_(actors["gestor"]).post(url).status_code == 200
    pagamento.refresh_from_db()
    assert pagamento.estado == Pagamento.Estado.CANCELADO


def test_cancelar_pagamento_pago_da_409(actors, as_):
    pagamento = PagamentoFactory(
        consulta=_consulta_realizada(actors),
        estado=Pagamento.Estado.PAGO,
        pago_em=timezone.now(),
    )
    resposta = as_(actors["cliente"]).post(f"{PAGAMENTOS}{pagamento.pk}/cancelar/")
    assert resposta.status_code == 409


def test_veterinario_nao_pode_pagar_consulta(actors, as_):
    consulta = _consulta_realizada(actors)
    resposta = as_(actors["veterinario"]).post(
        f"/api/v1/consultas/{consulta.pk}/pagar/", {}, format="json"
    )
    assert resposta.status_code == 403
