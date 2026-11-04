"""Autenticação (JWT), conta própria (/me/) e gestão de utilizadores (gestor)."""

import django_filters
from django.contrib.auth import get_user_model
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenBlacklistView, TokenObtainPairView

from clinica.permissions import GESTORES, VETERINARIOS, IsGestor

from .serializers import (
    MeSerializer,
    MudarPasswordSerializer,
    RegistoSerializer,
    UtilizadorSerializer,
)
from .services import desativar_utilizador, terminar_sessoes

User = get_user_model()


class LoginView(TokenObtainPairView):
    """POST /auth/token/ — login: devolve access e refresh. 10 tentativas/min por IP."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"


class LogoutView(TokenBlacklistView):
    """POST /auth/logout/ {"refresh": "..."} — põe o refresh na blacklist.

    O access token continua válido até expirar (30 min): é o custo de um JWT sem estado.
    """


class RegistoView(generics.CreateAPIView):
    """POST /auth/registo/ — um anónimo cria a sua conta de cliente (nunca outro papel)."""

    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = RegistoSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "registo"


class MeView(generics.RetrieveUpdateAPIView):
    """GET/PATCH /me/ — quem é o utilizador do token; muda só o nome e o e-mail."""

    serializer_class = MeSerializer
    http_method_names = ["get", "patch", "options", "head"]

    def get_object(self):
        return self.request.user


class MudarPasswordView(APIView):
    """POST /me/password/ — pede a password atual; termina as outras sessões."""

    serializer_class = MudarPasswordSerializer

    @extend_schema(request=MudarPasswordSerializer, responses={204: None})
    def post(self, request):
        serializer = MudarPasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["password_nova"])
        request.user.save(update_fields=["password"])
        terminar_sessoes(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UtilizadorFilter(django_filters.FilterSet):
    papel = django_filters.ChoiceFilter(
        choices=[("cliente", "Cliente"), ("veterinario", "Veterinário"), ("gestor", "Gestor")],
        method="filtrar_papel",
    )

    class Meta:
        model = User
        fields = ["is_active", "papel"]

    def filtrar_papel(self, queryset, name, value):
        if value == "gestor":
            return queryset.filter(groups__name=GESTORES)
        if value == "veterinario":
            return queryset.filter(groups__name=VETERINARIOS).exclude(groups__name=GESTORES)
        return queryset.exclude(groups__name__in=[GESTORES, VETERINARIOS])


class UtilizadorViewSet(viewsets.ReadOnlyModelViewSet):
    """/utilizadores/ — só o gestor; lista, detalhe e `desativar`. Nunca DELETE."""

    permission_classes = [IsAuthenticated, IsGestor]
    serializer_class = UtilizadorSerializer
    queryset = User.objects.prefetch_related("groups")
    filterset_class = UtilizadorFilter
    search_fields = ["username", "email", "first_name", "last_name"]
    ordering_fields = ["username", "date_joined"]
    ordering = ["username"]

    @extend_schema(
        request=None,
        responses={
            200: UtilizadorSerializer,
            409: OpenApiResponse(description="Já desativado, ou o gestor a desativar-se."),
        },
    )
    @action(detail=True, methods=["post"])
    def desativar(self, request, pk=None):
        user = desativar_utilizador(self.get_object(), por=request.user)
        return Response(self.get_serializer(self.get_queryset().get(pk=user.pk)).data)
