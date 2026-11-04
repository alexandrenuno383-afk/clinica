"""Fixtures partilhadas por todos os testes.

Uso típico:

    def test_cliente_nao_ve_animal_alheio(actors, as_):
        animal = AnimalFactory(dono=actors["outro_cliente"])
        r = as_(actors["cliente"]).get(f"/api/v1/animais/{animal.pk}/")
        assert r.status_code == 404
"""

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from accounts.factories import UserFactory
from clinica.factories import GestorFactory, VeterinarioFactory


@pytest.fixture(autouse=True)
def _limpar_cache_do_throttling():
    # O throttling guarda as contagens na cache; limpar entre testes evita 429 fantasma
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def actors(db):
    """Um utilizador por papel (e um segundo cliente e veterinário, para os 404).

    Os veterinários são Users; o perfil está em `actors["veterinario"].veterinario`.
    """
    return {
        "anon": None,
        "cliente": UserFactory(username="cliente"),
        "outro_cliente": UserFactory(username="outro_cliente"),
        "veterinario": VeterinarioFactory(user__username="veterinario").user,
        "outro_veterinario": VeterinarioFactory(user__username="outro_veterinario").user,
        "gestor": GestorFactory(username="gestor"),
    }


@pytest.fixture
def as_():
    """as_(user) → APIClient autenticado como esse user (None = anónimo)."""

    def _cliente(user):
        api = APIClient()
        if user is not None:
            api.force_authenticate(user=user)
        return api

    return _cliente
