"""Catálogo de serviços (/servicos/)."""

import django_filters
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from ..models import Servico
from ..permissions import GESTOR, papel
from ..serializers.servicos import ServicoSerializer
from ..services.servicos import apagar_servico

R409 = OpenApiResponse(description="O serviço já foi usado numa linha de consulta.")


class ServicoPermission(BasePermission):
    def has_permission(self, request, view):
        p = papel(request.user)
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return p is not None
        return p == GESTOR


class ServicoFilter(django_filters.FilterSet):
    class Meta:
        model = Servico
        fields = ["ativo"]


class ServicoViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, ServicoPermission]
    serializer_class = ServicoSerializer
    filterset_class = ServicoFilter
    search_fields = ["nome", "codigo"]
    ordering_fields = ["nome", "codigo", "preco", "duracao_min"]
    ordering = ["nome", "id"]

    def get_queryset(self):
        qs = Servico.objects.all()
        if papel(self.request.user) != GESTOR:
            qs = qs.filter(ativo=True)
        return qs

    @extend_schema(responses={204: None, 403: None, 404: None, 409: R409})
    def destroy(self, request, *args, **kwargs):
        apagar_servico(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)
