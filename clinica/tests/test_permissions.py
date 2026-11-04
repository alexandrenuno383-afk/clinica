"""papel(user): pertença a grupos, calculada uma vez por pedido."""

import pytest
from django.contrib.auth.models import AnonymousUser, Group

from accounts.factories import UserFactory
from clinica.permissions import (
    CLIENTE,
    GESTOR,
    GESTORES,
    VETERINARIO,
    VETERINARIOS,
    limpar_papel,
    papel,
)

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    "grupos,esperado",
    [([], CLIENTE), ([VETERINARIOS], VETERINARIO), ([GESTORES], GESTOR)],
)
def test_papel_vem_do_grupo(grupos, esperado):
    user = UserFactory()
    for nome in grupos:
        user.groups.add(Group.objects.get_or_create(name=nome)[0])
    assert papel(user) == esperado


def test_anonimo_nao_tem_papel():
    assert papel(AnonymousUser()) is None


def test_papel_custa_uma_query_e_fica_em_cache(django_assert_num_queries):
    user = UserFactory()
    with django_assert_num_queries(1):
        for _ in range(5):
            papel(user)


def test_mudar_grupos_invalida_o_papel_em_cache():
    user = UserFactory()
    assert papel(user) == CLIENTE
    user.groups.add(Group.objects.get_or_create(name=GESTORES)[0])
    assert papel(user) == GESTOR
    user.groups.clear()
    assert papel(user) == CLIENTE


def test_limpar_papel_quando_o_grupo_muda_pelo_outro_lado():
    user = UserFactory()
    assert papel(user) == CLIENTE
    Group.objects.get_or_create(name=VETERINARIOS)[0].user_set.add(user)
    assert papel(user) == CLIENTE  # a cache não sabe da mudança...
    limpar_papel(user)
    assert papel(user) == VETERINARIO  # ...até ser limpa
