"""Operações transacionais de contas e perfis veterinários."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction

from core.exceptions import Conflito

from ..models import Veterinario
from ..permissions import VETERINARIOS


@transaction.atomic
def criar_veterinario(**dados) -> Veterinario:
    """Cria utilizador, grupo e perfil como uma única operação."""
    User = get_user_model()
    try:
        user = User.objects.create_user(
            username=dados.pop("username"),
            email=dados.pop("email"),
            password=dados.pop("password"),
        )
        user.groups.add(Group.objects.get_or_create(name=VETERINARIOS)[0])
        return Veterinario.objects.create(user=user, **dados)
    except IntegrityError as exc:
        raise Conflito("Já existe um utilizador ou veterinário com estes dados únicos.") from exc


@transaction.atomic
def desativar_veterinario(veterinario: Veterinario) -> Veterinario:
    """Desativa o perfil e impede o início de novas sessões na mesma transação."""
    veterinario.ativo = False
    veterinario.save(update_fields=["ativo"])
    veterinario.user.is_active = False
    veterinario.user.save(update_fields=["is_active"])
    return veterinario
