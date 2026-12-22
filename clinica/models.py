"""Domínio da clínica: Veterinario, Animal, Servico, Consulta, LinhaConsulta, Pagamento.

O cliente é o próprio User (sem perfil separado). Os papéis são grupos Django
(`veterinarios`, `gestores`, criados pela migração 0002), nunca um campo no User.
"""

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Now


class Veterinario(models.Model):
    class Especialidade(models.TextChoices):
        GERAL = "geral", "Clínica geral"
        CIRURGIA = "cirurgia", "Cirurgia"
        DERMATOLOGIA = "dermatologia", "Dermatologia"
        CARDIOLOGIA = "cardiologia", "Cardiologia"
        EXOTICOS = "exoticos", "Animais exóticos"

    # PROTECT: um veterinário desativa-se, nunca se apaga (as consultas apontam para ele)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="veterinario"
    )
    nome = models.CharField(max_length=120)
    especialidade = models.CharField(
        max_length=20, choices=Especialidade, default=Especialidade.GERAL
    )
    # Cédula profissional da Ordem dos Médicos Veterinários
    cedula = models.CharField(max_length=20, unique=True)
    telefone = models.CharField(max_length=20, blank=True)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name_plural = "veterinários"

    def __str__(self):
        return self.nome


class Animal(models.Model):
    class Especie(models.TextChoices):
        CAO = "cao", "Cão"
        GATO = "gato", "Gato"
        AVE = "ave", "Ave"
        ROEDOR = "roedor", "Roedor"
        REPTIL = "reptil", "Réptil"
        OUTRO = "outro", "Outro"

    # PROTECT: não se apaga um cliente que ainda tem animais (e o histórico clínico)
    dono = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="animais"
    )
    nome = models.CharField(max_length=80)
    especie = models.CharField(max_length=10, choices=Especie)
    raca = models.CharField(max_length=80, blank=True)
    # Opcional: muitos animais adotados não têm data de nascimento conhecida
    data_nascimento = models.DateField(null=True, blank=True)
    arquivado = models.BooleanField(default=False)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nome", "id"]
        verbose_name_plural = "animais"
        constraints = [
            models.CheckConstraint(
                condition=Q(data_nascimento__lte=Now()), name="ck_animal_nascimento_nao_futuro"
            ),
        ]
        indexes = [
            # A lista "os meus animais (não arquivados)" filtra exatamente por isto
            models.Index(fields=["dono", "arquivado"], name="ix_animal_dono_arquivado"),
        ]

    def __str__(self):
        return f"{self.nome} ({self.get_especie_display()})"


class Servico(models.Model):
    """Catálogo de serviços (consulta geral, vacina, análises...). Desativa-se depois de usado."""

    codigo = models.CharField(max_length=20, unique=True)
    nome = models.CharField(max_length=120)
    preco = models.DecimalField(max_digits=8, decimal_places=2)
    duracao_min = models.PositiveSmallIntegerField(default=30)
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nome"]
        verbose_name = "serviço"
        constraints = [
            models.CheckConstraint(condition=Q(preco__gte=0), name="ck_servico_preco_nao_negativo"),
            models.CheckConstraint(condition=Q(duracao_min__gt=0), name="ck_servico_duracao_gt_0"),
        ]

    def __str__(self):
        return f"{self.codigo} · {self.nome}"


class Consulta(models.Model):
    class Estado(models.TextChoices):
        MARCADA = "marcada", "Marcada"
        REALIZADA = "realizada", "Realizada"
        CANCELADA = "cancelada", "Cancelada"

    # PROTECT nos dois: uma consulta é histórico clínico e de faturação, não desaparece
    animal = models.ForeignKey(Animal, on_delete=models.PROTECT, related_name="consultas")
    veterinario = models.ForeignKey(Veterinario, on_delete=models.PROTECT, related_name="consultas")
    inicio = models.DateTimeField()
    motivo = models.CharField(max_length=255, blank=True)
    # O estado só muda pelas ações (realizar, cancelar), nunca por PATCH
    estado = models.CharField(max_length=10, choices=Estado, default=Estado.MARCADA)
    # SET_NULL: saber quem marcou é útil, mas não deve impedir nada de ser apagado
    criada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="consultas_criadas",
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["inicio", "id"]
        constraints = [
            # Parcial: um veterinário não tem duas consultas ativas à mesma hora, mas uma
            # cancelada liberta o horário. É a base de dados que o garante, mesmo com
            # dois pedidos em simultâneo (o serviço traduz o IntegrityError em 409).
            models.UniqueConstraint(
                fields=["veterinario", "inicio"],
                condition=~Q(estado="cancelada"),
                name="uq_consulta_veterinario_inicio_ativa",
            ),
        ]
        indexes = [
            models.Index(fields=["veterinario", "inicio"], name="ix_consulta_vet_inicio"),
            models.Index(fields=["animal", "estado"], name="ix_consulta_animal_estado"),
        ]

    def __str__(self):
        return f"Consulta #{self.pk} · {self.animal} · {self.get_estado_display()}"


class LinhaConsulta(models.Model):
    # CASCADE: uma linha não existe sem a consulta (como um OrderItem sem Order)
    consulta = models.ForeignKey(Consulta, on_delete=models.CASCADE, related_name="linhas")
    # PROTECT: um serviço já faturado não se apaga, desativa-se
    servico = models.ForeignKey(Servico, on_delete=models.PROTECT, related_name="linhas")
    quantidade = models.PositiveSmallIntegerField(default=1)
    # Copiado do serviço pelo servidor no momento da marcação: o preço do catálogo
    # pode mudar depois sem alterar consultas antigas
    preco_unitario = models.DecimalField(max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["id"]
        verbose_name = "linha de consulta"
        verbose_name_plural = "linhas de consulta"
        constraints = [
            models.UniqueConstraint(
                fields=["consulta", "servico"], name="uq_linhaconsulta_consulta_servico"
            ),
            models.CheckConstraint(
                condition=Q(quantidade__gt=0), name="ck_linhaconsulta_quantidade_gt_0"
            ),
            models.CheckConstraint(
                condition=Q(preco_unitario__gte=0), name="ck_linhaconsulta_preco_nao_negativo"
            ),
        ]

    def __str__(self):
        return f"{self.quantidade} × {self.servico}"


class Pagamento(models.Model):
    class Metodo(models.TextChoices):
        MULTIBANCO = "multibanco", "Multibanco"
        MBWAY = "mbway", "MB WAY"
        CARTAO = "cartao", "Cartão"
        NUMERARIO = "numerario", "Numerário"

    class Estado(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        PAGO = "pago", "Pago"
        CANCELADO = "cancelado", "Cancelado"

    # OneToOne: no máximo um pagamento por consulta (a BD impede o segundo).
    # PROTECT: um pagamento é registo contabilístico, a consulta não se apaga por baixo dele
    consulta = models.OneToOneField(Consulta, on_delete=models.PROTECT, related_name="pagamento")
    # Calculado no servidor a partir das linhas; nunca vem do cliente
    valor = models.DecimalField(max_digits=10, decimal_places=2)
    metodo = models.CharField(max_length=10, choices=Metodo, default=Metodo.MULTIBANCO)
    estado = models.CharField(max_length=10, choices=Estado, default=Estado.PENDENTE)
    referencia = models.CharField(max_length=40, unique=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    pago_em = models.DateTimeField(null=True, blank=True)
    confirmado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pagamentos_confirmados",
    )

    class Meta:
        ordering = ["-criado_em", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(valor__gt=0), name="ck_pagamento_valor_gt_0"),
            # Um pagamento "pago" tem sempre data de pagamento
            models.CheckConstraint(
                condition=~Q(estado="pago") | Q(pago_em__isnull=False),
                name="ck_pagamento_pago_tem_data",
            ),
        ]
        indexes = [
            models.Index(fields=["estado", "criado_em"], name="ix_pagamento_estado_criado"),
            models.Index(fields=["criado_em", "id"], name="ix_pagamento_criado_id"),
        ]

    def __str__(self):
        return f"{self.referencia} · {self.valor} € · {self.get_estado_display()}"


class RegistoClinico(models.Model):
    """Ficha clínica de uma consulta realizada: diagnóstico, tratamento e peso.

    Só o veterinário da consulta escreve; o dono lê; ninguém apaga (é histórico clínico).
    """

    # PROTECT: o registo clínico prende a consulta e o veterinário (não há DELETE)
    # db_index=False: o índice nomeado em Meta.indexes substitui o índice automático da FK
    consulta = models.ForeignKey(
        Consulta, on_delete=models.PROTECT, related_name="registos", db_index=False
    )
    autor = models.ForeignKey(
        Veterinario, on_delete=models.PROTECT, related_name="registos_clinicos"
    )
    diagnostico = models.TextField()
    tratamento = models.TextField()
    observacoes = models.TextField(blank=True)
    peso_kg = models.DecimalField(max_digits=6, decimal_places=2)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-criado_em", "-id"]
        verbose_name = "registo clínico"
        verbose_name_plural = "registos clínicos"
        constraints = [
            models.CheckConstraint(condition=Q(peso_kg__gt=0), name="ck_registo_peso_gt_0"),
        ]
        indexes = [
            models.Index(fields=["consulta"], name="ix_registo_consulta"),
        ]

    def __str__(self):
        return f"Registo #{self.pk} · consulta #{self.consulta_id}"


class Horario(models.Model):
    """Janela semanal em que um veterinário pode receber consultas."""

    class DiaSemana(models.IntegerChoices):
        SEGUNDA = 0, "Segunda-feira"
        TERCA = 1, "Terça-feira"
        QUARTA = 2, "Quarta-feira"
        QUINTA = 3, "Quinta-feira"
        SEXTA = 4, "Sexta-feira"
        SABADO = 5, "Sábado"
        DOMINGO = 6, "Domingo"

    veterinario = models.ForeignKey(Veterinario, on_delete=models.CASCADE, related_name="horarios")
    dia_semana = models.IntegerField(choices=DiaSemana.choices)
    hora_inicio = models.TimeField()
    hora_fim = models.TimeField()
    ativo = models.BooleanField(default=True)

    class Meta:
        ordering = ["dia_semana", "hora_inicio", "id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(hora_fim__gt=F("hora_inicio")), name="ck_horario_fim_depois_inicio"
            ),
            models.UniqueConstraint(
                fields=["veterinario", "dia_semana", "hora_inicio"],
                name="uq_horario_vet_dia_inicio",
            ),
        ]
        indexes = [models.Index(fields=["veterinario", "dia_semana"], name="ix_horario_vet_dia")]

    def __str__(self):
        return (
            f"{self.veterinario} · {self.get_dia_semana_display()} · "
            f"{self.hora_inicio}–{self.hora_fim}"
        )


class Aviso(models.Model):
    """Email ao dono do animal sobre uma consulta (marcada, reagendada ou cancelada).

    Grava-se na mesma transação da mudança: ou ficam as duas, ou nenhuma. Quem envia é a
    tarefa Celery (`clinica/tasks.py`), depois do commit. Não guarda o endereço nem o texto
    do email: o destinatário lê-se do dono no momento do envio.
    """

    class Tipo(models.TextChoices):
        MARCADA = "marcada", "Consulta marcada"
        REAGENDADA = "reagendada", "Consulta reagendada"
        CANCELADA = "cancelada", "Consulta cancelada"

    class Estado(models.TextChoices):
        PENDENTE = "pendente", "Pendente"
        ENVIADO = "enviado", "Enviado"
        FALHOU = "falhou", "Falhou"

    consulta = models.ForeignKey(Consulta, on_delete=models.CASCADE, related_name="avisos")
    tipo = models.CharField(max_length=10, choices=Tipo)
    # A data que o email anuncia: a consulta pode voltar a mudar antes do envio
    inicio = models.DateTimeField()
    estado = models.CharField(max_length=10, choices=Estado, default=Estado.PENDENTE)
    tentativas = models.PositiveSmallIntegerField(default=0)
    criado_em = models.DateTimeField(auto_now_add=True)
    enviado_em = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-criado_em", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(estado="enviado") | Q(enviado_em__isnull=False),
                name="ck_aviso_enviado_tem_data",
            ),
        ]
        indexes = [
            # A tarefa periódica só procura pendentes; os enviados não ocupam o índice
            models.Index(
                fields=["criado_em"], condition=Q(estado="pendente"), name="ix_aviso_pendente"
            ),
        ]

    def __str__(self):
        return f"Aviso #{self.pk} · consulta #{self.consulta_id} · {self.get_estado_display()}"
