"""Perfis veterinários (/veterinarios/)."""

import django_filters
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from ..models import Veterinario
from ..permissions import CLIENTE, GESTOR, VETERINARIO, papel, queryset_por_papel
from ..serializers.veterinarios import (
    VeterinarioCriarSerializer,
    VeterinarioPublicoSerializer,
    VeterinarioSerializer,
)
from ..services.veterinarios import criar_veterinario, desativar_veterinario

R409 = OpenApiResponse(description="Já existe uma conta ou cédula com estes dados.")


class VeterinarioPermission(BasePermission):
    def has_permission(self, request, view):
        p = papel(request.user)
        if view.action == "create":
            return p == GESTOR
        if view.action == "partial_update":
            return p in (VETERINARIO, GESTOR)
        if view.action == "desativar":
            return p == GESTOR
        return p is not None

    def has_object_permission(self, request, view, obj):
        if view.action == "partial_update":
            # o gestor edita qualquer perfil; o veterinário só o seu
            return papel(request.user) == GESTOR or obj.user_id == request.user.pk
        return True


class VeterinarioFilter(django_filters.FilterSet):
    class Meta:
        model = Veterinario
        fields = ["especialidade", "ativo"]


@extend_schema_view(
    create=extend_schema(
        request=VeterinarioCriarSerializer,
        responses={201: VeterinarioSerializer, 400: None, 403: None, 409: R409},
    ),
    desativar=extend_schema(request=None, responses={200: VeterinarioSerializer, 403: None}),
)
class VeterinarioViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, VeterinarioPermission]
    serializer_class = VeterinarioSerializer
    filterset_class = VeterinarioFilter
    search_fields = ["nome", "especialidade"]
    ordering_fields = ["nome", "especialidade"]
    ordering = ["nome", "id"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        qs = Veterinario.objects.select_related("user")
        if getattr(self, "swagger_fake_view", False):
            return qs.none()
        p = papel(self.request.user)
        if p == CLIENTE:
            return qs.filter(ativo=True)
        return queryset_por_papel(self, qs, cliente="user", veterinario="user")

    def get_serializer_class(self):
        if self.action == "create":
            return VeterinarioCriarSerializer
        if papel(self.request.user) == CLIENTE:
            return VeterinarioPublicoSerializer
        return VeterinarioSerializer

    def create(self, request, *args, **kwargs):
        dados = VeterinarioCriarSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        veterinario = criar_veterinario(**dados.validated_data)
        return Response(VeterinarioSerializer(veterinario).data, status=status.HTTP_201_CREATED)

    @extend_schema(request=None, responses={200: VeterinarioSerializer, 403: None, 404: None})
    @action(detail=True, methods=["post"])
    def desativar(self, request, pk=None):
        veterinario = desativar_veterinario(self.get_object())
        return Response(VeterinarioSerializer(veterinario).data)
