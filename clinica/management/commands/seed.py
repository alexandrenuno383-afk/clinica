"""Populate a clean development database with repeatable clinic data."""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from accounts.factories import UserFactory
from clinica.factories import (
    AnimalFactory,
    HorarioFactory,
    LinhaConsultaFactory,
    PagamentoFactory,
    RegistoClinicoFactory,
    ServicoFactory,
    VeterinarioFactory,
)
from clinica.models import (
    Animal,
    Consulta,
    Horario,
    LinhaConsulta,
    Pagamento,
    RegistoClinico,
    Veterinario,
)
from clinica.permissions import GESTORES, VETERINARIOS

PASSWORD = "demo-pass-2026"
CLIENTES = ["cliente.maria", "cliente.joao", "cliente.sofia"]
VETERINARIOS_DEMO = [
    ("vet.ana", "Dra. Ana Silva", "OMV-DEMO-ANA"),
    ("vet.rui", "Dr. Rui Costa", "OMV-DEMO-RUI"),
]
SERVICOS_DEMO = [
    ("CONS-GERAL", "Consulta geral", Decimal("35.00")),
    ("VACINA", "Vacinação", Decimal("22.50")),
    ("ANALISE", "Análises clínicas", Decimal("18.00")),
    ("DESPAR", "Desparasitação", Decimal("12.00")),
    ("MICROCHIP", "Microchip", Decimal("25.00")),
    ("CIRURGIA", "Pequena cirurgia", Decimal("95.00")),
]


class Command(BaseCommand):
    help = "Create repeatable demonstration data for the clinic."

    def add_arguments(self, parser):
        parser.add_argument(
            "--animais",
            type=int,
            default=0,
            help="Add N extra investigation animals using bulk_create.",
        )

    @transaction.atomic
    def handle(self, *args, animais=0, **options):
        if animais < 0:
            raise CommandError("--animais tem de ser zero ou um inteiro positivo.")

        manager = self._user("gestor", gestor=True)
        vets = [self._vet(*dados) for dados in VETERINARIOS_DEMO]
        clients = [self._user(username) for username in CLIENTES]
        services = [self._service(*dados) for dados in SERVICOS_DEMO]
        self._horarios(vets)

        animals = self._base_animals(clients)
        self._extra_animals(clients, animais)
        self._consultations(animals, vets, services, manager)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed concluído: 1 gestor, 2 veterinários, 3 clientes, "
                f"{Animal.objects.count()} animais, 6 serviços."
            )
        )

    def _user(self, username, *, gestor=False):
        user = UserFactory(username=username, email=f"{username}@clinica.example")
        user.email = f"{username}@clinica.example"
        user.is_active = True
        user.set_password(PASSWORD)
        user.save(update_fields=["email", "is_active", "password"])
        if gestor:
            user.groups.add(Group.objects.get_or_create(name=GESTORES)[0])
        return user

    def _vet(self, username, nome, cedula):
        user = self._user(username)
        group = Group.objects.get_or_create(name=VETERINARIOS)[0]
        user.groups.add(group)
        try:
            vet = Veterinario.objects.get(user=user)
        except Veterinario.DoesNotExist:
            vet = VeterinarioFactory(
                user=user, nome=nome, cedula=cedula, telefone="210000000", ativo=True
            )
        else:
            vet.nome = nome
            vet.cedula = cedula
            vet.ativo = True
            vet.save(update_fields=["nome", "cedula", "ativo"])
        return vet

    def _service(self, codigo, nome, preco):
        return ServicoFactory(
            codigo=codigo,
            nome=nome,
            preco=preco,
            duracao_min=30,
            ativo=True,
        )

    def _horarios(self, vets):
        for vet in vets:
            if Horario.objects.filter(veterinario=vet, ativo=True).exists():
                continue
            for dia in range(5):
                HorarioFactory(
                    veterinario=vet,
                    dia_semana=dia,
                    hora_inicio=time(9, 0),
                    hora_fim=time(17, 0),
                    ativo=True,
                )

    def _base_animals(self, clients):
        nomes = ["Luna", "Max", "Milo", "Pipa", "Bobi", "Nina"]
        especies = [Animal.Especie.CAO, Animal.Especie.GATO]
        result = []
        for index, nome in enumerate(nomes):
            dono = clients[index // 2]
            try:
                animal = Animal.objects.get(dono=dono, nome=nome)
            except Animal.DoesNotExist:
                animal = AnimalFactory(
                    dono=dono, nome=nome, especie=especies[index % 2], raca="Mestiço"
                )
            result.append(animal)
        # Um animal arquivado, para a demonstração ter animais nos dois estados
        Animal.objects.filter(dono=clients[2], nome="Nina").update(arquivado=True)
        return result

    def _extra_animals(self, clients, count):
        if not count:
            return
        existing = set(
            Animal.objects.filter(nome__startswith="Investigação ").values_list("nome", flat=True)
        )
        missing = [
            Animal(
                dono=clients[(number - 1) % len(clients)],
                nome=f"Investigação {number:05d}",
                especie=Animal.Especie.CAO,
                raca="Mestiço",
            )
            for number in range(1, count + 1)
            if f"Investigação {number:05d}" not in existing
        ]
        Animal.objects.bulk_create(missing, batch_size=1000)

    def _consultations(self, animals, vets, services, manager):
        estados = [
            Consulta.Estado.MARCADA,
            Consulta.Estado.REALIZADA,
            Consulta.Estado.REALIZADA,
            Consulta.Estado.CANCELADA,
            Consulta.Estado.REALIZADA,  # 5.º animal = da cliente.sofia (todos têm consultas)
        ]
        base_day = timezone.localdate() + timedelta(days=7)
        for index, estado in enumerate(estados):
            animal = animals[index]
            vet = vets[index % len(vets)]
            inicio = timezone.make_aware(
                datetime.combine(base_day + timedelta(days=index), time(10 + index % 6, 0))
            )
            consulta, created = Consulta.objects.get_or_create(
                animal=animal,
                motivo=f"Consulta demonstrativa {index + 1}",
                defaults={
                    "veterinario": vet,
                    "inicio": inicio,
                    "estado": estado,
                    "criada_por": animal.dono,
                },
            )
            if not created and consulta.estado != estado:
                consulta.estado = estado
                consulta.veterinario = vet
                consulta.save(update_fields=["estado", "veterinario"])
            for servico in services[index % len(services) : index % len(services) + 2]:
                if not LinhaConsulta.objects.filter(consulta=consulta, servico=servico).exists():
                    LinhaConsultaFactory(consulta=consulta, servico=servico, quantidade=1)

            if estado == Consulta.Estado.REALIZADA:
                total = sum(
                    (linha.quantidade * linha.preco_unitario for linha in consulta.linhas.all()),
                    start=Decimal("0.00"),
                )
                if not Pagamento.objects.filter(consulta=consulta).exists():
                    pagamento_dados = {
                        "consulta": consulta,
                        "valor": total,
                        "metodo": Pagamento.Metodo.MULTIBANCO,
                    }
                    if index == 1:
                        pagamento_dados.update(
                            estado=Pagamento.Estado.PAGO,
                            pago_em=timezone.now(),
                            confirmado_por=manager,
                        )
                    PagamentoFactory(**pagamento_dados)
                if not RegistoClinico.objects.filter(consulta=consulta).exists():
                    RegistoClinicoFactory(consulta=consulta, autor=vet)
