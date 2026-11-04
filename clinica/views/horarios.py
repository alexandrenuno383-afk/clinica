"""Horários semanais (/horarios/)."""

import django_filters
from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.permissions import BasePermission, IsAuthenticated

from ..models import Horario
from ..permissions import CLIENTE, GESTOR, VETERINARIO, papel
from ..serializers.horarios import HorarioSerializer


class HorarioPermission(BasePermission):
    def has_permission(self, request, view):
        p = papel(request.user)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return p is not None
        return p in (VETERINARIO, GESTOR)


class HorarioFilter(django_filters.FilterSet):
    class Meta:
        model = Horario
        fields = ["veterinario", "dia_semana", "ativo"]


@extend_schema(tags=["Horários"])
class HorarioViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, HorarioPermission]
    serializer_class = HorarioSerializer
    filterset_class = HorarioFilter
    search_fields = ["veterinario__nome"]
    ordering_fields = ["dia_semana", "hora_inicio", "hora_fim"]
    ordering = ["dia_semana", "hora_inicio", "id"]

    def get_queryset(self):
        qs = Horario.objects.select_related("veterinario__user")
        if getattr(self, "swagger_fake_view", False):
            return qs.none()
        p = papel(self.request.user)
        if p == GESTOR:
            return qs
        if p == VETERINARIO:
            return qs.filter(veterinario__user=self.request.user)
        if p == CLIENTE:
            return qs.filter(ativo=True)
        return qs.none()

    def perform_create(self, serializer):
        if papel(self.request.user) == VETERINARIO:
            serializer.save(veterinario=self.request.user.veterinario)
        else:
            serializer.save()
