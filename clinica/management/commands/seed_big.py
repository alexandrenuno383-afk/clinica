"""Volume para medir (Ficha 06): dezenas de milhares de consultas sobre os dados do seed.

    uv run python manage.py seed            # primeiro: utilizadores, animais, serviços…
    uv run python manage.py seed_big        # 50 000 consultas (+ linhas, pagamentos, registos)
    uv run python manage.py seed_big --consultas 100000

Separado do `seed` do M2 de propósito: o seed de demonstração continua pequeno e legível;
este só existe para as medições terem volume. Com 5 consultas tudo é rápido — um índice
em falta ou um GROUP BY caro só se vê com dezenas de milhares de linhas.

- Usa os animais, veterinários e serviços que já existem (não cria pessoas).
- `bulk_create` em lotes de 5 000: um INSERT por lote, nunca um `create()` por linha.
- Estados desiguais: 9 em cada 10 realizadas, 1 em 10 marcada (como numa clínica a sério,
  e é nos estados raros que um índice mais ajuda).
- Repetível: as consultas deste comando têm o motivo `seed_big …`; correr outra vez apaga-as
  (e às suas linhas, pagamentos e registos) e volta a criá-las.
"""

from datetime import timedelta
from decimal import Decimal
from time import perf_counter

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.utils import timezone

from clinica.models import (
    Animal,
    Consulta,
    LinhaConsulta,
    Pagamento,
    RegistoClinico,
    Servico,
    Veterinario,
)

MARCA = "seed_big"  # prefixo do motivo: é assim que o comando reconhece o que criou
LOTE = 5_000

# Apagar por SQL: o .delete() do ORM carregaria 100 000 objetos para memória só para
# seguir o CASCADE. A ordem respeita os PROTECT (registos e pagamentos primeiro).
APAGAR_SQL = [
    "DELETE FROM clinica_registoclinico WHERE consulta_id IN {consultas}",
    "DELETE FROM clinica_pagamento WHERE consulta_id IN {consultas}",
    "DELETE FROM clinica_linhaconsulta WHERE consulta_id IN {consultas}",
    "DELETE FROM clinica_consulta WHERE id IN {consultas}",
]
CONSULTAS_SQL = "(SELECT id FROM clinica_consulta WHERE motivo LIKE %s)"

# criado_em é auto_now_add: o bulk_create põe "agora" em todas. Um UPDATE espalha as
# datas para trás da consulta (até 30 dias antes do início), como no BIG_SQL da referência.
DATAS_SQL = [
    """UPDATE clinica_consulta
       SET criado_em = inicio - (random() * interval '30 days'), atualizado_em = inicio
       WHERE motivo LIKE %s""",
    """UPDATE clinica_pagamento AS p SET criado_em = c.inicio + interval '1 hour'
       FROM clinica_consulta AS c WHERE p.consulta_id = c.id AND c.motivo LIKE %s""",
    """UPDATE clinica_registoclinico AS r
       SET criado_em = c.inicio + interval '40 minutes', atualizado_em = c.inicio
       FROM clinica_consulta AS c WHERE r.consulta_id = c.id AND c.motivo LIKE %s""",
]
TABELAS = ["consulta", "linhaconsulta", "pagamento", "registoclinico"]


class Command(BaseCommand):
    help = "Create tens of thousands of consultations for performance measurements."

    def add_arguments(self, parser):
        parser.add_argument("--consultas", type=int, default=50_000)

    def handle(self, *args, consultas, **options):
        animais = list(Animal.objects.values_list("id", flat=True).order_by("id"))
        vets = list(Veterinario.objects.order_by("id"))
        servicos = list(Servico.objects.order_by("id"))
        if not animais or not vets or len(servicos) < 2:
            raise CommandError("Faltam dados base: corre primeiro `manage.py seed`.")

        inicio = perf_counter()
        with transaction.atomic():
            self._apagar()
            criadas = self._criar(consultas, animais, vets, servicos)
            with connection.cursor() as cur:
                for sql in DATAS_SQL:
                    cur.execute(sql, [f"{MARCA}%"])
        # Estatísticas novas para o planeador (fora da transação: ANALYZE não precisa dela)
        with connection.cursor() as cur:
            for tabela in TABELAS:
                cur.execute(f"ANALYZE clinica_{tabela}")

        segundos = perf_counter() - inicio
        self.stdout.write(self.style.SUCCESS(f"seed_big: +{criadas} consultas em {segundos:.1f}s"))
        for modelo in (Consulta, LinhaConsulta, Pagamento, RegistoClinico):
            self.stdout.write(f"  {modelo._meta.db_table:<26} {modelo.objects.count():>8}")

    def _apagar(self):
        with connection.cursor() as cur:
            for sql in APAGAR_SQL:
                cur.execute(sql.format(consultas=CONSULTAS_SQL), [f"{MARCA}%"])

    def _criar(self, total, animais, vets, servicos):
        # Começa ~2 anos para trás e avança 30 min por consulta de cada veterinário. Evita
        # também os instantes já usados por consultas fora do seed_big (a constraint da BD
        # cobre todos os estados exceto cancelada).
        origem = timezone.now().replace(minute=0, second=0, microsecond=0) - timedelta(days=730)
        nv, ns = len(vets), len(servicos)
        ocupados = set(
            Consulta.objects.exclude(estado=Consulta.Estado.CANCELADA).values_list(
                "veterinario_id", "inicio"
            )
        )
        criadas = 0
        for base in range(0, total, LOTE):
            indices = range(base, min(base + LOTE, total))
            lote = []
            for i in indices:
                veterinario = vets[i % nv]
                inicio = origem + timedelta(minutes=30 * (i // nv))
                while (veterinario.pk, inicio) in ocupados:
                    inicio += timedelta(minutes=1)
                ocupados.add((veterinario.pk, inicio))
                lote.append(
                    Consulta(
                        animal_id=animais[i % len(animais)],
                        veterinario=veterinario,
                        inicio=inicio,
                        motivo=f"{MARCA} #{i}",
                        estado=(
                            Consulta.Estado.MARCADA if i % 10 == 0 else Consulta.Estado.REALIZADA
                        ),
                        criada_por_id=None,
                    )
                )
            # No PostgreSQL o bulk_create devolve os ids: as linhas-filhas precisam deles
            Consulta.objects.bulk_create(lote, batch_size=LOTE)
            self._filhas(lote, indices, servicos, ns)
            criadas += len(lote)
        return criadas

    def _filhas(self, lote, indices, servicos, ns):
        linhas, pagamentos, registos = [], [], []
        for i, consulta in zip(indices, lote, strict=True):
            # duas linhas com serviços diferentes (a UniqueConstraint (consulta, serviço))
            par = [servicos[i % ns], servicos[(i + 3) % ns]]
            if par[0] == par[1]:
                par = par[:1]
            linhas += [
                LinhaConsulta(
                    consulta=consulta,
                    servico=s,
                    quantidade=1 + (i + k) % 2,
                    preco_unitario=s.preco,
                )
                for k, s in enumerate(par)
            ]
            if consulta.estado != Consulta.Estado.REALIZADA:
                continue
            if i % 2 == 0:  # metade das realizadas tem pagamento; 4 em 5 desses já pagos
                total = sum(
                    ((1 + (i + k) % 2) * s.preco for k, s in enumerate(par)), start=Decimal(0)
                )
                pago = i % 5 != 0
                pagamentos.append(
                    Pagamento(
                        consulta=consulta,
                        valor=total,
                        metodo=Pagamento.Metodo.values[i % len(Pagamento.Metodo.values)],
                        estado=Pagamento.Estado.PAGO if pago else Pagamento.Estado.PENDENTE,
                        pago_em=consulta.inicio + timedelta(hours=1) if pago else None,
                        referencia=f"BIG-{consulta.pk}",
                    )
                )
            if i % 3 == 0:  # um terço das realizadas tem registo clínico
                registos.append(
                    RegistoClinico(
                        consulta=consulta,
                        autor=consulta.veterinario,
                        diagnostico="Sem alterações relevantes.",
                        tratamento="Nenhum.",
                        peso_kg=Decimal(3 + i % 40),
                    )
                )
        LinhaConsulta.objects.bulk_create(linhas, batch_size=LOTE)
        Pagamento.objects.bulk_create(pagamentos, batch_size=LOTE)
        RegistoClinico.objects.bulk_create(registos, batch_size=LOTE)
