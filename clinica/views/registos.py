"""Registos clínicos (/registos-clinicos/) — o recurso extra do Tiago.

- o veterinário da consulta cria e edita (só em consultas realizadas, senão 409);
- o dono lê os dos seus animais; o veterinário lê os das suas consultas;
- o gestor lê todos mas não escreve; ninguém apaga (405).
"""

import django_filters
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from ..models import RegistoClinico
from ..permissions import VETERINARIO, papel, queryset_por_papel
from ..serializers.registos import RegistoClinicoSerializer
from ..services.registos import atualizar_registo, criar_registo

R400 = OpenApiResponse(description="Dados inválidos (erros por campo, RFC 9457).")
R409 = OpenApiResponse(description="A consulta não está realizada.")


class RegistoClinicoPermission(BasePermission):
    """Leitura para quem vê o registo (queryset); escrita só para o veterinário da consulta."""

    def has_permission(self, request, view):
        if view.action in ("create", "partial_update"):
            return papel(request.user) == VETERINARIO  # cliente e gestor: 403
        return papel(request.user) is not None

    def has_object_permission(self, request, view, obj):
        if view.action == "partial_update":
            return obj.consulta.veterinario.user_id == request.user.pk
        return True


class RegistoClinicoFilter(django_filters.FilterSet):
    animal = django_filters.NumberFilter(field_name="consulta__animal")
    criado_depois = django_filters.IsoDateTimeFilter(field_name="criado_em", lookup_expr="gte")
    criado_antes = django_filters.IsoDateTimeFilter(field_name="criado_em", lookup_expr="lte")

    class Meta:
        model = RegistoClinico
        fields = ["consulta", "animal", "criado_depois", "criado_antes"]


@extend_schema_view(
    # O 400 (erros por campo) faltava no schema do M1: a SPA mostra-o ao lado de cada campo
    create=extend_schema(
        responses={201: RegistoClinicoSerializer, 400: R400, 403: None, 409: R409}
    ),
    partial_update=extend_schema(
        responses={200: RegistoClinicoSerializer, 400: R400, 403: None, 404: None, 409: R409}
    ),
)
class RegistoClinicoViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, RegistoClinicoPermission]
    serializer_class = RegistoClinicoSerializer
    filterset_class = RegistoClinicoFilter
    search_fields = ["diagnostico"]
    ordering_fields = ["criado_em", "peso_kg"]
    ordering = ["-criado_em", "-id"]
    # Sem PUT e sem DELETE (405): o registo clínico é histórico, corrige-se por PATCH
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        # Detalhe simples e determinístico (2 JOINs, sem prefetch): base do estudo de cache
        qs = RegistoClinico.objects.select_related(
            "consulta__animal", "consulta__veterinario", "autor"
        )
        return queryset_por_papel(
            self, qs, cliente="consulta__animal__dono", veterinario="consulta__veterinario__user"
        )

    def create(self, request, *args, **kwargs):
        dados = self.get_serializer(data=request.data)
        dados.is_valid(raise_exception=True)
        registo = criar_registo(user=request.user, **dados.validated_data)
        return Response(self.get_serializer(registo).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        registo = self.get_object()
        dados = self.get_serializer(registo, data=request.data, partial=True)
        dados.is_valid(raise_exception=True)
        registo = atualizar_registo(registo, **dados.validated_data)
        return Response(self.get_serializer(registo).data)
