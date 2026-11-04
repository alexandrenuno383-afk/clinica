"""Pagamentos (/pagamentos/) com leitura por papel e ações de estado explícitas."""

import django_filters
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from ..models import Pagamento
from ..permissions import CLIENTE, GESTOR, papel, queryset_por_papel
from ..serializers.pagamentos import PagamentoSerializer
from ..services.pagamentos import cancelar_pagamento, confirmar_pagamento

R409 = OpenApiResponse(description="O estado atual do pagamento não permite a operação.")


class PagamentoPermission(BasePermission):
    def has_permission(self, request, view):
        p = papel(request.user)
        if view.action == "confirmar":
            return p == GESTOR
        if view.action == "cancelar":
            return p in (CLIENTE, GESTOR)
        return p is not None

    def has_object_permission(self, request, view, obj):
        if view.action == "confirmar":
            return papel(request.user) == GESTOR
        if view.action == "cancelar":
            # o dono do animal ou o gestor (o veterinário só lê)
            return papel(request.user) == GESTOR or obj.consulta.animal.dono_id == request.user.pk
        return True


class PagamentoFilter(django_filters.FilterSet):
    class Meta:
        model = Pagamento
        fields = ["estado", "metodo", "consulta"]


class PagamentoViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [IsAuthenticated, PagamentoPermission]
    serializer_class = PagamentoSerializer
    filterset_class = PagamentoFilter
    search_fields = ["referencia", "consulta__animal__nome"]
    ordering_fields = ["criado_em", "valor", "estado"]
    ordering = ["-criado_em", "-id"]

    def get_queryset(self):
        qs = Pagamento.objects.select_related("consulta__animal", "consulta__veterinario__user")
        return queryset_por_papel(
            self,
            qs,
            cliente="consulta__animal__dono",
            veterinario="consulta__veterinario__user",
        )

    @extend_schema(
        request=None, responses={200: PagamentoSerializer, 403: None, 404: None, 409: R409}
    )
    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        pagamento = cancelar_pagamento(self.get_object())
        return Response(self.get_serializer(pagamento).data)

    @extend_schema(
        request=None, responses={200: PagamentoSerializer, 403: None, 404: None, 409: R409}
    )
    @action(detail=True, methods=["post"])
    def confirmar(self, request, pk=None):
        pagamento = confirmar_pagamento(self.get_object(), gestor=request.user)
        return Response(self.get_serializer(pagamento).data)
