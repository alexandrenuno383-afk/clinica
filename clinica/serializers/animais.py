"""Serializer de animais com dono controlado conforme o papel de quem chama."""

from rest_framework import serializers

from accounts.models import User

from ..models import Animal
from ..permissions import GESTOR, papel


class AnimalSerializer(serializers.ModelSerializer):
    dono_nome = serializers.CharField(source="dono.get_full_name", read_only=True)

    class Meta:
        model = Animal
        fields = [
            "id",
            "dono",
            "dono_nome",
            "nome",
            "especie",
            "raca",
            "data_nascimento",
            "arquivado",
            "criado_em",
        ]
        read_only_fields = ["id", "dono", "dono_nome", "arquivado", "criado_em"]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user and user.is_authenticated and papel(user) == GESTOR:
            fields["dono"].read_only = False
            fields["dono"].queryset = user.__class__.objects.filter(is_active=True)
        return fields


class AnimalEscritaSerializer(serializers.ModelSerializer):
    """Forma de escrita para o OpenAPI: só o gestor indica o dono."""

    dono = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(is_active=True), required=False
    )

    class Meta:
        model = Animal
        fields = ["dono", "nome", "especie", "raca", "data_nascimento"]
