"""Hardening: os campos sensíveis são só de leitura em TODOS os serializers da API.

Percorre os módulos `clinica.serializers.*` e `accounts.serializers`, por isso um
serializer novo fica coberto sem mexer neste teste. Se um campo da lista tiver de
ser escrito de propósito, acrescenta-o a PERMITIDOS com o motivo.
"""

import importlib
import inspect
import pkgutil

import pytest
from rest_framework import serializers

import clinica.serializers

# Estados (só mudam pelas ações), dinheiro calculado no servidor, auditoria e papel
SENSIVEIS = {
    "dono",
    "estado",
    "total",
    "valor",
    "preco_unitario",
    "subtotal",
    "referencia",
    "pago_em",
    "confirmado_por",
    "criada_por",
    "criado_em",
    "atualizado_em",
    "papel",
    "groups",
    "is_staff",
    "is_superuser",
    "is_active",
    "last_login",
    "date_joined",
}

# (serializer, campo) que podem ser escritos de propósito
PERMITIDOS = {
    ("AnimalEscritaSerializer", "dono"),
    ("HorarioEscritaSerializer", "veterinario"),
}


def _serializers():
    modulos = [importlib.import_module("accounts.serializers")]
    for info in pkgutil.iter_modules(clinica.serializers.__path__):
        modulos.append(importlib.import_module(f"clinica.serializers.{info.name}"))
    for modulo in modulos:
        for nome, classe in inspect.getmembers(modulo, inspect.isclass):
            if issubclass(classe, serializers.Serializer) and classe.__module__ == modulo.__name__:
                yield pytest.param(classe, id=nome)


@pytest.mark.parametrize("classe", list(_serializers()))
def test_campos_sensiveis_sao_so_de_leitura(classe):
    campos = classe().get_fields()
    escreviveis = {
        nome
        for nome, campo in campos.items()
        if (
            (
                nome in SENSIVEIS
                or (
                    classe.__name__ in ("HorarioSerializer", "HorarioEscritaSerializer")
                    and nome == "veterinario"
                )
            )
            and not campo.read_only
            and (classe.__name__, nome) not in PERMITIDOS
        )
    }
    assert not escreviveis, f"{classe.__name__}: {sorted(escreviveis)} devem ser read_only"
