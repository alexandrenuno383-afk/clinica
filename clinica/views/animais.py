"""Animais (/animais/) com acesso limitado pelo papel e pelo dono."""

import django_filters
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from ..models import Animal
from ..permissions import CLIENTE, GESTOR, papel, queryset_por_papel
from ..serializers.animais import AnimalEscritaSerializer, AnimalSerializer
from ..services.animais import apagar_animal, arquivar_animal

R404 = OpenApiResponse(description="O animal não existe ou não é visível para quem chama.")
R409 = OpenApiResponse(description="O animal tem consultas e não pode ser apagado.")


class AnimalPermission(BasePermission):
    """Clientes e gestores escrevem; veterinários só leem os animais das suas consultas."""

    def has_permission(self, request, view):
        p = papel(request.user)
        if view.action in ("create", "update", "partial_update", "destroy", "arquivar"):
            return p in (CLIENTE, GESTOR)
        return p is not None

    def has_object_permission(self, request, view, obj):
        p = papel(request.user)
        if p == GESTOR:
            return True
        if p == CLIENTE:
            return obj.dono_id == request.user.pk
        return request.method in ("GET", "HEAD", "OPTIONS")


class AnimalFilter(django_filters.FilterSet):
    class Meta:
        model = Animal
        fields = ["especie", "arquivado", "dono"]


@extend_schema_view(
    create=extend_schema(request=AnimalEscritaSerializer),
    update=extend_schema(request=AnimalEscritaSerializer),
    partial_update=extend_schema(request=AnimalEscritaSerializer(partial=True)),
)
class AnimalViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, AnimalPermission]
    serializer_class = AnimalSerializer
    filterset_class = AnimalFilter
    search_fields = ["nome", "raca"]
    ordering_fields = ["nome", "especie", "criado_em", "data_nascimento"]
    ordering = ["nome", "id"]
    http_method_names = ["get", "post", "put", "patch", "delete", "head", "options"]

    def get_queryset(self):
        qs = Animal.objects.select_related("dono").distinct()
        return queryset_por_papel(
            self, qs, cliente="dono", veterinario="consultas__veterinario__user"
        )

    def perform_create(self, serializer):
        if papel(self.request.user) == CLIENTE:
            serializer.save(dono=self.request.user)
        else:
            serializer.save()

    @extend_schema(
        request=None,
        responses={200: AnimalSerializer, 403: None, 404: R404},
        description="Arquiva o animal e conserva as consultas e o respetivo histórico.",
    )
    @action(detail=True, methods=["post"])
    def arquivar(self, request, pk=None):
        animal = arquivar_animal(self.get_object())
        return Response(self.get_serializer(animal).data, status=status.HTTP_200_OK)

    @extend_schema(responses={204: None, 403: None, 404: R404, 409: R409})
    def destroy(self, request, *args, **kwargs):
        apagar_animal(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)
