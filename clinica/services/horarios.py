"""Regras para horários dos veterinários e validação da marcação."""

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from ..models import Horario, Veterinario

BLOCO = timedelta(minutes=30)  # duração de uma marcação (ver services/consultas.py)


def validar_sem_sobreposicao(
    *, veterinario, dia_semana, hora_inicio, hora_fim, ativo, excluir=None
):
    """Rejeita janelas ativas que se sobrepõem no mesmo dia e veterinário."""
    if not ativo:
        return
    qs = Horario.objects.filter(
        veterinario=veterinario,
        dia_semana=dia_semana,
        ativo=True,
        hora_inicio__lt=hora_fim,
        hora_fim__gt=hora_inicio,
    )
    if excluir is not None:
        qs = qs.exclude(pk=excluir.pk)
    if qs.exists():
        raise ValidationError({"hora_inicio": "Este horário sobrepõe-se a outro horário ativo."})


def _bloquear_veterinarios(*ids):
    """Serializa alterações de horários do mesmo veterinário, incluindo mudanças de dono."""
    list(Veterinario.objects.select_for_update().filter(pk__in=set(ids)).order_by("pk"))


@transaction.atomic
def criar_horario(**dados) -> Horario:
    """Valida e cria a janela enquanto mantém bloqueado o veterinário."""
    veterinario = dados["veterinario"]
    _bloquear_veterinarios(veterinario.pk)
    validar_sem_sobreposicao(
        veterinario=veterinario,
        dia_semana=dados["dia_semana"],
        hora_inicio=dados["hora_inicio"],
        hora_fim=dados["hora_fim"],
        ativo=dados.get("ativo", True),
    )
    return Horario.objects.create(**dados)


@transaction.atomic
def atualizar_horario(horario: Horario, **dados) -> Horario:
    """Valida e atualiza a janela com os veterinários envolvidos bloqueados."""
    atual = Horario.objects.select_for_update().get(pk=horario.pk)
    novo_veterinario = dados.get("veterinario", atual.veterinario)
    _bloquear_veterinarios(atual.veterinario_id, novo_veterinario.pk)

    for campo, valor in dados.items():
        setattr(atual, campo, valor)
    validar_sem_sobreposicao(
        veterinario=atual.veterinario,
        dia_semana=atual.dia_semana,
        hora_inicio=atual.hora_inicio,
        hora_fim=atual.hora_fim,
        ativo=atual.ativo,
        excluir=atual,
    )
    atual.save()
    return atual


def veterinario_tem_horario(vet: Veterinario, inicio) -> bool:
    """Aceita qualquer hora se não há horários ativos; caso contrário exige cobertura."""
    horarios = Horario.objects.filter(veterinario=vet, ativo=True)
    if not horarios.exists():
        return True
    local = timezone.localtime(inicio)
    # O bloco inteiro (30 min) tem de caber na janela, não só a hora de início
    return horarios.filter(
        dia_semana=local.weekday(),
        hora_inicio__lte=local.time(),
        hora_fim__gte=(local + BLOCO).time(),
    ).exists()
