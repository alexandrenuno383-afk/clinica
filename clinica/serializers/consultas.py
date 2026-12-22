"""Serializers das consultas e das linhas (campos explícitos, nunca "__all__").

Três formas da consulta:
- ConsultaSerializer: leitura (lista, detalhe e resposta de todas as escritas);
- ConsultaCriarSerializer: o corpo do POST, com as linhas;
- ConsultaAlterarSerializer: o corpo do PATCH (inicio, motivo, veterinario).
As regras de negócio não estão aqui: estão em services/consultas.py.
"""

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from ..models import Animal, Aviso, Consulta, LinhaConsulta, Pagamento, Servico, Veterinario
from ..permissions import is_gestor


class LinhaConsultaSerializer(serializers.ModelSerializer):
    servico_nome = serializers.CharField(source="servico.nome", read_only=True)
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = LinhaConsulta
        fields = [
            "id",
            "consulta",
            "servico",
            "servico_nome",
            "quantidade",
            "preco_unitario",
            "subtotal",
        ]
        # As linhas só se criam com a consulta; o preço é copiado pelo servidor
        read_only_fields = fields

    def get_subtotal(self, obj) -> str:
        # Decimal × int continua Decimal; sai como string, como os outros valores
        return str(obj.quantidade * obj.preco_unitario)


class ConsultaSerializer(serializers.ModelSerializer):
    animal_nome = serializers.CharField(source="animal.nome", read_only=True)
    veterinario_nome = serializers.CharField(source="veterinario.nome", read_only=True)
    linhas = LinhaConsultaSerializer(many=True, read_only=True)
    # Calculado na base de dados (annotate + Coalesce no get_queryset do viewset)
    total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    pagamento_estado = serializers.SerializerMethodField()

    @extend_schema_field(serializers.ChoiceField(choices=Pagamento.Estado.choices, allow_null=True))
    def get_pagamento_estado(self, obj):
        pagamento = getattr(obj, "pagamento", None)
        return pagamento.estado if pagamento is not None else None

    class Meta:
        model = Consulta
        fields = [
            "id",
            "animal",
            "animal_nome",
            "veterinario",
            "veterinario_nome",
            "inicio",
            "motivo",
            "estado",
            "linhas",
            "total",
            "pagamento_estado",
            "criada_por",
            "criado_em",
            "atualizado_em",
        ]
        read_only_fields = fields


class AvisoSerializer(serializers.ModelSerializer):
    """O estado do email ao dono; nunca o endereço nem o texto."""

    class Meta:
        model = Aviso
        fields = ["id", "tipo", "inicio", "estado", "criado_em", "enviado_em"]
        read_only_fields = fields


class LinhaNovaSerializer(serializers.Serializer):
    """Uma linha do POST: só o serviço e a quantidade (o preço vem do catálogo)."""

    servico = serializers.PrimaryKeyRelatedField(queryset=Servico.objects.all())
    quantidade = serializers.IntegerField(min_value=1, default=1)


class ConsultaCriarSerializer(serializers.Serializer):
    animal = serializers.PrimaryKeyRelatedField(queryset=Animal.objects.all())
    veterinario = serializers.PrimaryKeyRelatedField(queryset=Veterinario.objects.all())
    inicio = serializers.DateTimeField()
    motivo = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    linhas = LinhaNovaSerializer(many=True, allow_empty=False)

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        user = getattr(request, "user", None)
        # O cliente só pode escolher os seus animais (um alheio dá "não existe", não 403);
        # só no serializer de topo (erro 7 das fichas: não correr em aninhados)
        if self.parent is None and user and user.is_authenticated and not is_gestor(user):
            fields["animal"].queryset = Animal.objects.filter(dono=user)
        return fields


class ConsultaAlterarSerializer(serializers.Serializer):
    """PATCH: todos opcionais; `veterinario` só é aceite ao gestor (ver o serviço)."""

    inicio = serializers.DateTimeField(required=False)
    motivo = serializers.CharField(max_length=255, required=False, allow_blank=True)
    veterinario = serializers.PrimaryKeyRelatedField(
        queryset=Veterinario.objects.all(), required=False
    )
