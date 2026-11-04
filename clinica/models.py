"""Domínio da clínica: Veterinario, Animal, Servico, Consulta, LinhaConsulta, Pagamento.

O cliente é o próprio User (sem perfil separado). Os papéis são grupos Django
(`veterinarios`, `gestores`, criados pela migração 0002), nunca um campo no User.
"""

from django.conf import settings
from django.db import models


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
