"""Endpoint autenticado para perguntas sobre dados visíveis na clínica."""

from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from clinica.permissions import CLIENTE, GESTOR, VETERINARIO, papel
from clinica.serializers.assistente import (
    PerguntaAssistenteSerializer,
    RespostaAssistenteSerializer,
)
from clinica.services.assistente import responder


class AssistenteView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "assistente"

    @extend_schema(
        request=PerguntaAssistenteSerializer,
        responses={
            200: RespostaAssistenteSerializer,
            400: OpenApiResponse(description="Pergunta vazia ou demasiado longa."),
            403: OpenApiResponse(description="Papel não autorizado."),
            503: OpenApiResponse(description="Assistente não configurado ou indisponível."),
        },
        description=(
            "Responde em linguagem natural sobre dados da clínica que o papel autenticado pode "
            "consultar. As ferramentas de leitura aplicam filtros por papel no backend."
        ),
    )
    def post(self, request):
        if papel(request.user) not in (CLIENTE, VETERINARIO, GESTOR):
            raise PermissionDenied("O assistente está disponível a utilizadores da clínica.")

        dados = PerguntaAssistenteSerializer(data=request.data)
        dados.is_valid(raise_exception=True)
        texto = responder(dados.validated_data["pergunta"], request.user)
        return Response({"resposta": texto})
