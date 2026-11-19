"""Horários semanais (/horarios/)."""

import django_filters
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated

from ..models import Horario
from ..permissions import CLIENTE, GESTOR, VETERINARIO, papel
from ..serializers.horarios import HorarioEscritaSerializer, HorarioSerializer


class HorarioPermission(BasePermission):
    def has_permission(self, request, view):
        p = papel(request.user)
        if request.method in SAFE_METHODS:
            return p is not None
        return p in (VETERINARIO, GESTOR)

    def has_object_permission(self, request, view, obj):
        # 2.ª camada (o queryset já esconde os horários de outros veterinários):
        # o gestor altera qualquer horário; o veterinário só os seus
        if request.method in SAFE_METHODS:
            return True
        p = papel(request.user)
        return p == GESTOR or (p == VETERINARIO and obj.veterinario.user_id == request.user.pk)


class HorarioFilter(django_filters.FilterSet):
    class Meta:
        model = Horario
        fields = ["veterinario", "dia_semana", "ativo"]


R400 = OpenApiResponse(description="Dados inválidos ou sobreposição com outro horário ativo.")
R404 = OpenApiResponse(description="O horário não existe ou é de outro veterinário.")


@extend_schema(tags=["Horários"])
@extend_schema_view(
    create=extend_schema(
        request=HorarioEscritaSerializer, responses={201: HorarioSerializer, 400: R400, 403: None}
    ),
    update=extend_schema(
        request=HorarioEscritaSerializer,
        responses={200: HorarioSerializer, 400: R400, 403: None, 404: R404},
    ),
    partial_update=extend_schema(
        request=HorarioEscritaSerializer(partial=True),
        responses={200: HorarioSerializer, 400: R400, 403: None, 404: R404},
    ),
    destroy=extend_schema(responses={204: None, 403: None, 404: R404}),
)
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
