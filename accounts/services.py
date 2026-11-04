"""Regras de negócio das contas."""

from django.db import transaction
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from core.exceptions import Conflito


def terminar_sessoes(user):
    """Põe na blacklist todos os refresh tokens do user (as outras sessões deixam de renovar)."""
    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


@transaction.atomic
def desativar_utilizador(user, por):
    """Desativa a conta (nunca se apaga: tem animais, consultas, pagamentos).

    Com `is_active=False` o JWTAuthentication recusa o access token (401) e os refresh
    vão para a blacklist. Os grupos ficam como estavam (o histórico do papel mantém-se).
    """
    user = type(user).objects.select_for_update().get(pk=user.pk)
    if user.pk == por.pk:
        raise Conflito("Um gestor não se pode desativar a si próprio.")
    if not user.is_active:
        raise Conflito("A conta já está desativada.")
    user.is_active = False
    user.save(update_fields=["is_active"])
    terminar_sessoes(user)
    return user
