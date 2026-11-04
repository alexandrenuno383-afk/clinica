"""Serializers de leitura e criação dos pagamentos."""

from rest_framework import serializers

from ..models import Pagamento


class PagamentoSerializer(serializers.ModelSerializer):
    consulta_animal = serializers.IntegerField(source="consulta.animal_id", read_only=True)

    class Meta:
        model = Pagamento
        fields = [
            "id",
            "consulta",
            "consulta_animal",
            "valor",
            "metodo",
            "estado",
            "referencia",
            "criado_em",
            "pago_em",
            "confirmado_por",
        ]
        read_only_fields = fields


class PagarConsultaSerializer(serializers.Serializer):
    metodo = serializers.ChoiceField(choices=Pagamento.Metodo.choices, required=False)

    def validate(self, attrs):
        attrs.setdefault("metodo", Pagamento.Metodo.MULTIBANCO)
        return attrs
