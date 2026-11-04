"""Factories (factory_boy) para os testes e para o seed."""

from datetime import datetime, time, timedelta
from decimal import Decimal

import factory
from django.contrib.auth.models import Group
from django.utils import timezone

from accounts.factories import UserFactory

from .models import (
    Animal,
    Consulta,
    Horario,
    LinhaConsulta,
    Pagamento,
    RegistoClinico,
    Servico,
    Veterinario,
)
from .permissions import GESTORES, VETERINARIOS


def proximo_horario(n):
    """Um horário válido e distinto por n: daqui a n+2 dias, às 10h de Lisboa."""
    dia = timezone.localdate() + timedelta(days=n + 2)
    return timezone.make_aware(datetime.combine(dia, time(10, 0)))


def _juntar_ao_grupo(user, nome):
    # get_or_create: com transactional_db os grupos da migração podem já não existir
    user.groups.add(Group.objects.get_or_create(name=nome)[0])


class GestorFactory(UserFactory):
    class Meta:
        skip_postgeneration_save = True

    username = factory.Sequence(lambda n: f"gestor{n:03d}")

    @factory.post_generation
    def grupo(self, create, extracted, **kwargs):
        if create:
            _juntar_ao_grupo(self, GESTORES)


class VeterinarioFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Veterinario
        skip_postgeneration_save = True

    user = factory.SubFactory(UserFactory, username=factory.Sequence(lambda n: f"vet{n:03d}"))
    nome = factory.LazyAttribute(lambda o: f"Dr. {o.user.first_name} {o.user.last_name}")
    especialidade = Veterinario.Especialidade.GERAL
    cedula = factory.Sequence(lambda n: f"OMV-{n:05d}")
    telefone = "220000000"
    ativo = True

    @factory.post_generation
    def grupo(self, create, extracted, **kwargs):
        if create:
            _juntar_ao_grupo(self.user, VETERINARIOS)


class AnimalFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Animal

    dono = factory.SubFactory(UserFactory)
    nome = factory.Faker("first_name")
    especie = Animal.Especie.CAO
    raca = "Rafeiro"
    data_nascimento = factory.LazyFunction(lambda: timezone.localdate() - timedelta(days=3 * 365))


class ServicoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Servico
        django_get_or_create = ("codigo",)

    codigo = factory.Sequence(lambda n: f"SRV{n:03d}")
    nome = factory.Sequence(lambda n: f"Serviço {n}")
    preco = Decimal("25.00")
    duracao_min = 30
    ativo = True


class ConsultaFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Consulta

    animal = factory.SubFactory(AnimalFactory)
    veterinario = factory.SubFactory(VeterinarioFactory)
    inicio = factory.Sequence(proximo_horario)
    motivo = "Check-up anual"
    estado = Consulta.Estado.MARCADA
    criada_por = factory.SelfAttribute("animal.dono")


class LinhaConsultaFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = LinhaConsulta

    consulta = factory.SubFactory(ConsultaFactory)
    servico = factory.SubFactory(ServicoFactory)
    quantidade = 1
    # Como no serviço real: o preço é copiado do catálogo
    preco_unitario = factory.SelfAttribute("servico.preco")


class PagamentoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Pagamento

    consulta = factory.SubFactory(ConsultaFactory, estado=Consulta.Estado.REALIZADA)
    valor = Decimal("25.00")
    metodo = Pagamento.Metodo.MULTIBANCO
    estado = Pagamento.Estado.PENDENTE
    referencia = factory.Sequence(lambda n: f"PAG-{n:06d}")


class RegistoClinicoFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = RegistoClinico

    # Só há registos de consultas realizadas, escritos pelo veterinário da consulta
    consulta = factory.SubFactory(ConsultaFactory, estado=Consulta.Estado.REALIZADA)
    autor = factory.SelfAttribute("consulta.veterinario")
    diagnostico = "Saudável"
    tratamento = "Nenhum"
    peso_kg = Decimal("12.40")


class HorarioFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Horario

    veterinario = factory.SubFactory(VeterinarioFactory)
    dia_semana = Horario.DiaSemana.SEGUNDA
    hora_inicio = time(9, 0)
    hora_fim = time(17, 0)
    ativo = True
