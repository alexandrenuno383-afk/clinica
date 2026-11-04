"""Regras dos registos clínicos (as fichas clínicas das consultas)."""

from django.db import transaction

from core.exceptions import Conflito

from ..models import Consulta, RegistoClinico


def _exigir_realizada(consulta):
    if consulta.estado != Consulta.Estado.REALIZADA:
        raise Conflito(
            f"A consulta está {consulta.estado}; só se escreve o registo de uma consulta realizada."
        )


@transaction.atomic
def criar_registo(*, user, consulta, **dados):
    """Cria o registo de uma consulta realizada. O autor é o veterinário do token.

    Bloqueia a consulta (SELECT ... FOR UPDATE) para o estado não mudar a meio.
    Quem pode (só o veterinário da consulta) já foi verificado pela permissão e pelo
    queryset do serializer.
    """
    consulta = Consulta.objects.select_for_update().get(pk=consulta.pk)
    _exigir_realizada(consulta)
    return RegistoClinico.objects.create(consulta=consulta, autor=user.veterinario, **dados)


@transaction.atomic
def atualizar_registo(registo, **dados):
    """Corrige o diagnóstico, o tratamento, as observações ou o peso (a consulta não muda)."""
    registo = (
        RegistoClinico.objects.select_for_update().select_related("consulta").get(pk=registo.pk)
    )
    _exigir_realizada(registo.consulta)
    for campo, valor in dados.items():
        setattr(registo, campo, valor)
    registo.save()
    return registo
