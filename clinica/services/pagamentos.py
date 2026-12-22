"""Transições concorrentes e atómicas dos pagamentos."""

from uuid import uuid4

from django.db import IntegrityError, transaction
from django.db.models import DecimalField, F, Sum
from django.utils import timezone

from core.exceptions import Conflito

from ..models import Consulta, Pagamento

DINHEIRO = DecimalField(max_digits=10, decimal_places=2)


@transaction.atomic
def pagar_consulta(consulta: Consulta, *, metodo: str) -> Pagamento:
    """Cria o pagamento pendente com o total das linhas calculado na base de dados."""
    consulta = Consulta.objects.select_for_update().get(pk=consulta.pk)
    if consulta.estado != Consulta.Estado.REALIZADA:
        raise Conflito("Só é possível pagar uma consulta realizada.")
    pagamento = Pagamento.objects.select_for_update().filter(consulta=consulta).first()
    if pagamento is not None and pagamento.estado != Pagamento.Estado.CANCELADO:
        raise Conflito("Esta consulta já tem um pagamento.")
    total = consulta.linhas.aggregate(
        total=Sum(F("quantidade") * F("preco_unitario"), output_field=DINHEIRO)
    )["total"]
    if total is None or total <= 0:
        raise Conflito("A consulta não tem um total positivo para pagar.")
    if pagamento is not None:
        pagamento.valor = total
        pagamento.metodo = metodo
        pagamento.referencia = f"CL-{uuid4().hex[:32]}"
        pagamento.estado = Pagamento.Estado.PENDENTE
        pagamento.pago_em = None
        pagamento.confirmado_por = None
        pagamento.save(
            update_fields=[
                "valor",
                "metodo",
                "referencia",
                "estado",
                "pago_em",
                "confirmado_por",
            ]
        )
        return pagamento
    try:
        return Pagamento.objects.create(
            consulta=consulta,
            valor=total,
            metodo=metodo,
            estado=Pagamento.Estado.PENDENTE,
            referencia=f"CL-{uuid4().hex[:32]}",
        )
    except IntegrityError as exc:
        raise Conflito("Esta consulta já tem um pagamento.") from exc


@transaction.atomic
def confirmar_pagamento(pagamento: Pagamento, *, gestor) -> Pagamento:
    """Marca um pagamento pendente como pago e regista quem o confirmou."""
    pagamento = Pagamento.objects.select_for_update().get(pk=pagamento.pk)
    if pagamento.estado != Pagamento.Estado.PENDENTE:
        raise Conflito("Só é possível confirmar um pagamento pendente.")
    pagamento.estado = Pagamento.Estado.PAGO
    pagamento.pago_em = timezone.now()
    pagamento.confirmado_por = gestor
    pagamento.save(update_fields=["estado", "pago_em", "confirmado_por"])
    return pagamento


@transaction.atomic
def cancelar_pagamento(pagamento: Pagamento) -> Pagamento:
    """Cancela um pagamento pendente, sem apagar o registo financeiro."""
    pagamento = Pagamento.objects.select_for_update().get(pk=pagamento.pk)
    if pagamento.estado != Pagamento.Estado.PENDENTE:
        raise Conflito("Só é possível cancelar um pagamento pendente.")
    pagamento.estado = Pagamento.Estado.CANCELADO
    pagamento.save(update_fields=["estado"])
    return pagamento
