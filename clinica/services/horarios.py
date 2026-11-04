"""Regras para horários dos veterinários e validação da marcação."""

from django.utils import timezone

from ..models import Horario, Veterinario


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
        from rest_framework.exceptions import ValidationError

        raise ValidationError({"hora_inicio": "Este horário sobrepõe-se a outro horário ativo."})


def veterinario_tem_horario(vet: Veterinario, inicio) -> bool:
    """Aceita qualquer hora se não há horários ativos; caso contrário exige cobertura."""
    horarios = Horario.objects.filter(veterinario=vet, ativo=True)
    if not horarios.exists():
        return True
    local = timezone.localtime(inicio)
    return horarios.filter(
        dia_semana=local.weekday(),
        hora_inicio__lte=local.time(),
        hora_fim__gt=local.time(),
    ).exists()
