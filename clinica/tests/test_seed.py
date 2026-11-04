"""The development seed is repeatable and supports bulk investigation data."""

import pytest
from django.core.management import call_command

from accounts.models import User
from clinica.models import (
    Animal,
    Consulta,
    Horario,
    Pagamento,
    RegistoClinico,
    Servico,
    Veterinario,
)

pytestmark = pytest.mark.django_db


def test_seed_pode_correr_duas_vezes_sem_duplicar():
    call_command("seed")
    primeira = {
        modelo: modelo.objects.count()
        for modelo in (User, Animal, Servico, Consulta, Horario, Pagamento, RegistoClinico)
    }
    call_command("seed")
    segunda = {
        modelo: modelo.objects.count()
        for modelo in (User, Animal, Servico, Consulta, Horario, Pagamento, RegistoClinico)
    }
    assert primeira == segunda
    assert Animal.objects.count() == 6
    assert User.objects.count() == 6
    assert Veterinario.objects.count() == 2
    assert Horario.objects.count() == 10
    assert Servico.objects.count() == 6
    assert Consulta.objects.filter(estado=Consulta.Estado.MARCADA).exists()
    assert Consulta.objects.filter(estado=Consulta.Estado.REALIZADA).exists()
    assert Consulta.objects.filter(estado=Consulta.Estado.CANCELADA).exists()
    assert Pagamento.objects.filter(estado=Pagamento.Estado.PENDENTE).exists()
    assert Pagamento.objects.filter(estado=Pagamento.Estado.PAGO).exists()
    assert RegistoClinico.objects.exists()
    assert Animal.objects.filter(arquivado=True).count() == 1
    # Os 3 clientes têm consultas (o enunciado pede ≥ 3 donos com objetos em vários estados)
    for cliente in ("cliente.maria", "cliente.joao", "cliente.sofia"):
        assert Consulta.objects.filter(animal__dono__username=cliente).exists(), cliente
    for username in (
        "gestor",
        "vet.ana",
        "vet.rui",
        "cliente.maria",
        "cliente.joao",
        "cliente.sofia",
    ):
        assert User.objects.get(username=username).check_password("demo-pass-2026")


def test_seed_cria_animais_extra_com_bulk_create_idempotente():
    call_command("seed", "--animais=7")
    call_command("seed", "--animais=7")
    assert Animal.objects.filter(nome__startswith="Investigação ").count() == 7
