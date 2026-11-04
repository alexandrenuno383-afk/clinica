"""Cria os grupos dos papéis em todos os ambientes (dev, CI, prod).

O cliente não tem grupo: é qualquer utilizador autenticado que não seja
veterinário nem gestor.
"""

from django.db import migrations

GRUPOS = ["veterinarios", "gestores"]


def criar_grupos(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    for nome in GRUPOS:
        Group.objects.get_or_create(name=nome)


def apagar_grupos(apps, schema_editor):
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name__in=GRUPOS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("clinica", "0001_initial"),
    ]

    operations = [migrations.RunPython(criar_grupos, apagar_grupos)]
