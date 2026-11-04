"""papel(user): pertença a grupos, calculada uma vez por pedido."""

import pytest
from django.contrib.auth.models import AnonymousUser, Group

from accounts.factories import UserFactory
from clinica.permissions import CLIENTE, GESTOR, GESTORES, VETERINARIO, VETERINARIOS, papel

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
