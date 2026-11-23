"""Serializer de horários; o veterinário vem do token quando cria o próprio."""

from rest_framework import serializers

from ..models import Horario, Veterinario
from ..permissions import GESTOR, VETERINARIO, papel
from ..services.horarios import atualizar_horario, criar_horario, validar_sem_sobreposicao


class HorarioEscritaSerializer(serializers.ModelSerializer):
    """Forma de escrita OpenAPI; o veterinário é opcional para quem cria o próprio."""

    veterinario = serializers.PrimaryKeyRelatedField(
        queryset=Veterinario.objects.filter(ativo=True), required=False
    )

    class Meta:
        model = Horario
        fields = ["veterinario", "dia_semana", "hora_inicio", "hora_fim", "ativo"]


class HorarioSerializer(serializers.ModelSerializer):
    class Meta:
        model = Horario
        fields = ["id", "veterinario", "dia_semana", "hora_inicio", "hora_fim", "ativo"]
        read_only_fields = ["id", "veterinario"]

    def get_fields(self):
        fields = super().get_fields()
        request = self.context.get("request")
        user = getattr(request, "user", None)
        if user and user.is_authenticated and papel(user) == GESTOR:
            fields["veterinario"].read_only = False
            fields["veterinario"].queryset = Veterinario.objects.filter(ativo=True)
        return fields

    def validate(self, attrs):
        instance = self.instance
        request = self.context.get("request")
        user = getattr(request, "user", None)
        vet = attrs.get("veterinario", getattr(instance, "veterinario", None))
        if user and user.is_authenticated and papel(user) == VETERINARIO:
            vet = user.veterinario
        dia = attrs.get("dia_semana", getattr(instance, "dia_semana", None))
        inicio = attrs.get("hora_inicio", getattr(instance, "hora_inicio", None))
        fim = attrs.get("hora_fim", getattr(instance, "hora_fim", None))
        ativo = attrs.get("ativo", getattr(instance, "ativo", True))
        if inicio is not None and fim is not None and fim <= inicio:
            raise serializers.ValidationError(
                {"hora_fim": "Tem de ser posterior à hora de início."}
            )
        if vet is not None and dia is not None and inicio is not None and fim is not None:
            validar_sem_sobreposicao(
                veterinario=vet,
                dia_semana=dia,
                hora_inicio=inicio,
                hora_fim=fim,
                ativo=ativo,
                excluir=instance,
            )
        return attrs

    def create(self, validated_data):
        return criar_horario(**validated_data)

    def update(self, instance, validated_data):
        return atualizar_horario(instance, **validated_data)
