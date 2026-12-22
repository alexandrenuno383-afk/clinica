"""Ficha 06 — o seed_big é repetível e não toca nas consultas do seed de demonstração."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from clinica.models import Animal, Consulta, LinhaConsulta, Pagamento, RegistoClinico, Veterinario

pytestmark = pytest.mark.django_db


def _contagens():
    return [m.objects.count() for m in (Consulta, LinhaConsulta, Pagamento, RegistoClinico)]


def test_seed_big_pode_correr_duas_vezes(capsys):
    call_command("seed")
    demo = Consulta.objects.count()
    call_command("seed_big", consultas=40)
    primeira = _contagens()
    call_command("seed_big", consultas=40)
    assert _contagens() == primeira
    big = Consulta.objects.filter(motivo__startswith="seed_big")
    assert big.count() == 40 and Consulta.objects.count() == demo + 40
    # estados desiguais: 1 em 10 marcada, as outras realizadas
    assert big.filter(estado=Consulta.Estado.MARCADA).count() == 4
    # criado_em espalhado pelo UPDATE (o auto_now_add tinha posto "agora" em todas)
    assert big.values("criado_em").distinct().count() > 1
    assert "+40 consultas" in capsys.readouterr().out


def test_seed_big_sem_dados_base_explica_o_que_fazer():
    from django.core.management.base import CommandError

    with pytest.raises(CommandError, match="seed"):
        call_command("seed_big", consultas=10)


def test_seed_big_desvia_de_consulta_existente_sem_a_alterar():
    call_command("seed")
    veterinario = Veterinario.objects.order_by("id").first()
    animal = Animal.objects.order_by("id").first()
    assert veterinario is not None and animal is not None
    inicio = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(days=730)
    existente = Consulta.objects.create(
        animal=animal,
        veterinario=veterinario,
        inicio=inicio,
        motivo="consulta que não pertence ao seed_big",
        estado=Consulta.Estado.MARCADA,
    )

    call_command("seed_big", consultas=10)

    existente.refresh_from_db()
    criada = Consulta.objects.get(motivo="seed_big #0")
    assert existente.inicio == inicio
    assert criada.veterinario_id == veterinario.pk
    assert criada.inicio != inicio
    assert Consulta.objects.filter(motivo__startswith="seed_big").count() == 10
