"""Serializer do catálogo de serviços."""

from rest_framework import serializers

from ..models import Servico


class ServicoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Servico
        fields = ["id", "codigo", "nome", "preco", "duracao_min", "ativo"]
        read_only_fields = ["id"]
