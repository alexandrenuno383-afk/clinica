"""Serializer dos registos clínicos."""

from decimal import Decimal

from rest_framework import serializers

from ..models import Consulta, RegistoClinico


class RegistoClinicoSerializer(serializers.ModelSerializer):
    animal = serializers.IntegerField(source="consulta.animal_id", read_only=True)
    animal_nome = serializers.CharField(source="consulta.animal.nome", read_only=True)
    autor_nome = serializers.CharField(source="autor.nome", read_only=True)
    peso_kg = serializers.DecimalField(max_digits=6, decimal_places=2, min_value=Decimal("0.01"))

    class Meta:
        model = RegistoClinico
        fields = [
            "id",
            "consulta",
            "animal",
            "animal_nome",
            "autor",
            "autor_nome",
            "diagnostico",
            "tratamento",
            "observacoes",
            "peso_kg",
            "criado_em",
            "atualizado_em",
        ]
        # O autor vem do token; as datas são do servidor
        read_only_fields = ["autor", "criado_em", "atualizado_em"]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if self.parent is None and user and user.is_authenticated:
            # Só se escreve nas consultas do próprio veterinário (uma alheia dá "não existe")
            fields["consulta"].queryset = Consulta.objects.filter(veterinario__user=user)
        if self.instance is not None:
            # Um registo não muda de consulta
            fields["consulta"].read_only = True
        return fields
