"""Serializers públicos, completos e de criação dos veterinários."""

from rest_framework import serializers

from ..models import Veterinario


class VeterinarioPublicoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Veterinario
        fields = ["id", "nome", "especialidade", "ativo"]
        read_only_fields = fields


class VeterinarioSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = Veterinario
        fields = [
            "id",
            "username",
            "email",
            "nome",
            "especialidade",
            "cedula",
            "telefone",
            "ativo",
        ]
        read_only_fields = ["id", "username", "email", "especialidade", "ativo"]


class VeterinarioCriarSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=12)
    nome = serializers.CharField(max_length=120)
    especialidade = serializers.ChoiceField(choices=Veterinario.Especialidade.choices)
    cedula = serializers.CharField(max_length=20)
    telefone = serializers.CharField(max_length=20, allow_blank=True, required=False, default="")

    def validate_username(self, value):
        from django.contrib.auth import get_user_model

        if get_user_model().objects.filter(username=value).exists():
            raise serializers.ValidationError("Este nome de utilizador já está em uso.")
        return value

    def validate_cedula(self, value):
        if Veterinario.objects.filter(cedula=value).exists():
            raise serializers.ValidationError("Esta cédula já está registada.")
        return value
