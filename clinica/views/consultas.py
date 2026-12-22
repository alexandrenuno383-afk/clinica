"""Consultas (/consultas/) e linhas de consulta (/linhas-consulta/).

Duas camadas de autorização:
1. get_queryset → cada papel só vê as suas (uma alheia dá 404, nem se confirma que existe);
2. ConsultaPermission.has_object_permission → o que cada papel pode fazer à consulta.
As regras de negócio estão em services/consultas.py; aqui fica só o HTTP.
"""

import django_filters
from django.db.models import DecimalField, F, OuterRef, Prefetch, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import BasePermission, IsAuthenticated
from rest_framework.response import Response

from ..models import Consulta, LinhaConsulta
from ..permissions import CLIENTE, GESTOR, VETERINARIO, papel, queryset_por_papel
from ..serializers.consultas import (
    AvisoSerializer,
    ConsultaAlterarSerializer,
    ConsultaCriarSerializer,
    ConsultaSerializer,
    LinhaConsultaSerializer,
)
from ..serializers.pagamentos import PagamentoSerializer, PagarConsultaSerializer
from ..services.consultas import (
    alterar_consulta,
    cancelar_consulta,
    criar_consulta,
    realizar_consulta,
)
from ..services.pagamentos import pagar_consulta

DINHEIRO = DecimalField(max_digits=10, decimal_places=2)

R400 = OpenApiResponse(description="Dados inválidos (erros por campo, RFC 9457).")
R404 = OpenApiResponse(description="A consulta não existe ou não é visível para quem chama.")
R409 = OpenApiResponse(description="Estado não permite a operação, ou horário ocupado.")


class ConsultaPermission(BasePermission):
    """Quem pode fazer o quê (o queryset já escondeu as consultas alheias).

    Os papéis por ação verificam-se aqui, depois do get_object: assim um veterinário
    que tenta mexer na consulta de outro recebe 404 (não a vê), e não 403.
    """

    def has_permission(self, request, view):
        p = papel(request.user)
        if view.action == "create":
            return p in (CLIENTE, GESTOR)  # o veterinário não marca consultas
        return p is not None

    def has_object_permission(self, request, view, obj):
        p = papel(request.user)
        if p == GESTOR:
            return True
        if view.action == "partial_update":
            return p == CLIENTE  # reagendar; o veterinário não altera a marcação
        if view.action == "realizar":
            return p == VETERINARIO and obj.veterinario.user_id == request.user.pk
        if view.action == "pagar":
            return p == CLIENTE  # o dono (o queryset do cliente só tem as suas)
        # retrieve e cancelar: quem a vê (o dono ou o veterinário da consulta)
        return True


class ConsultaFilter(django_filters.FilterSet):
    inicio_depois = django_filters.IsoDateTimeFilter(field_name="inicio", lookup_expr="gte")
    inicio_antes = django_filters.IsoDateTimeFilter(field_name="inicio", lookup_expr="lte")

    class Meta:
        model = Consulta
        fields = ["estado", "animal", "veterinario", "inicio_depois", "inicio_antes"]


class ConsultaViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated, ConsultaPermission]
    serializer_class = ConsultaSerializer
    filterset_class = ConsultaFilter
    search_fields = ["motivo", "animal__nome", "veterinario__nome"]
    ordering_fields = ["inicio", "criado_em", "total"]
    ordering = ["inicio", "id"]
    # Sem PUT (alterações parciais por PATCH) e sem DELETE (cancela-se, não se apaga): 405
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        # 3 queries por página, seja qual for o tamanho: COUNT, consultas (com animal,
        # veterinário e o total já somado) e as linhas de todas as consultas da página
        linhas = LinhaConsulta.objects.select_related("servico")
        # Ficha 06: o total é uma subquery correlacionada, não annotate(Sum("linhas__…")).
        # O Sum com JOIN obrigava a juntar TODAS as linhas e a agrupar TODAS as consultas
        # (GROUP BY) antes de ordenar e cortar 20; o COUNT herdava o mesmo JOIN. Assim o
        # total só se calcula para as consultas da página, e o count() deixa de fora a
        # anotação (não é usada em filtros) e fica um COUNT(*) simples.
        total = (
            LinhaConsulta.objects.filter(consulta=OuterRef("pk"))
            .values("consulta")
            .annotate(soma=Sum(F("quantidade") * F("preco_unitario"), output_field=DINHEIRO))
            .values("soma")
        )
        qs = (
            Consulta.objects.select_related("animal", "veterinario", "pagamento")
            .prefetch_related(Prefetch("linhas", queryset=linhas))
            .annotate(
                total=Coalesce(
                    Subquery(total, output_field=DINHEIRO), Value(0, output_field=DINHEIRO)
                )
            )
        )
        return queryset_por_papel(self, qs, cliente="animal__dono", veterinario="veterinario__user")

    def _resposta(self, consulta, codigo=status.HTTP_200_OK):
        # Relê pelo get_queryset para a resposta trazer as linhas e o total
        return Response(ConsultaSerializer(self.get_queryset().get(pk=consulta.pk)).data, codigo)

    @extend_schema(
        request=ConsultaCriarSerializer,
        responses={201: ConsultaSerializer, 400: R400, 403: None, 409: R409},
        description="Marca uma consulta com as suas linhas, numa só transação (tudo ou nada).",
    )
    def create(self, request, *args, **kwargs):
        dados = ConsultaCriarSerializer(data=request.data, context={"request": request})
        dados.is_valid(raise_exception=True)
        consulta = criar_consulta(user=request.user, **dados.validated_data)
        return self._resposta(consulta, status.HTTP_201_CREATED)

    @extend_schema(
        request=ConsultaAlterarSerializer,
        responses={200: ConsultaSerializer, 400: R400, 403: None, 404: R404, 409: R409},
        description="Reagenda (`inicio`) ou corrige o `motivo`; só o gestor muda o `veterinario`.",
    )
    def partial_update(self, request, *args, **kwargs):
        consulta = self.get_object()
        dados = ConsultaAlterarSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        consulta = alterar_consulta(consulta, user=request.user, **dados.validated_data)
        return self._resposta(consulta)

    @extend_schema(
        request=None, responses={200: ConsultaSerializer, 403: None, 404: R404, 409: R409}
    )
    @action(detail=True, methods=["post"])
    def realizar(self, request, pk=None):
        """marcada → realizada: o veterinário da consulta ou o gestor."""
        return self._resposta(realizar_consulta(self.get_object()))

    @extend_schema(
        request=None, responses={200: ConsultaSerializer, 400: R400, 404: R404, 409: R409}
    )
    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        """marcada → cancelada: o dono (com ≥ 24 h), o veterinário da consulta ou o gestor."""
        return self._resposta(cancelar_consulta(self.get_object(), user=request.user))

    @extend_schema(
        request=PagarConsultaSerializer,
        responses={201: PagamentoSerializer, 400: R400, 403: None, 404: R404, 409: R409},
        description=(
            "Cria o pagamento pendente com o total calculado a partir das linhas da consulta; "
            "um pagamento cancelado é reaberto com nova referência."
        ),
    )
    @action(detail=True, methods=["post"])
    def pagar(self, request, pk=None):
        """O dono da consulta ou o gestor cria o pagamento pendente."""
        consulta = self.get_object()
        dados = PagarConsultaSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        pagamento = pagar_consulta(consulta, metodo=dados.validated_data["metodo"])
        return Response(PagamentoSerializer(pagamento).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        responses={200: AvisoSerializer(many=True), 404: R404},
        description="Os emails ao dono sobre esta consulta e o estado do envio (sem paginação).",
    )
    @action(detail=True, methods=["get"], pagination_class=None, filter_backends=[])
    def avisos(self, request, pk=None):
        """Quem vê a consulta vê os seus avisos; a SPA pergunta até deixar de haver pendentes."""
        return Response(AvisoSerializer(self.get_object().avisos.all(), many=True).data)


class LinhaConsultaViewSet(viewsets.ReadOnlyModelViewSet):
    """Só leitura: as linhas criam-se com a consulta (POST /consultas/)."""

    serializer_class = LinhaConsultaSerializer
    filterset_fields = ["consulta", "servico"]
    search_fields = ["servico__nome", "servico__codigo"]
    ordering_fields = ["id", "quantidade", "preco_unitario"]
    ordering = ["id"]

    def get_queryset(self):
        qs = LinhaConsulta.objects.select_related("servico")
        return queryset_por_papel(
            self, qs, cliente="consulta__animal__dono", veterinario="consulta__veterinario__user"
        )
