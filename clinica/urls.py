"""Rotas da API sob /api/v1/ (um viewset por recurso).

Cada membro descomenta a linha do seu recurso quando o viewset existir; os
registos ficam já aqui para os dois branches não mexerem nas mesmas linhas.
"""

from django.urls import path
from rest_framework.routers import DefaultRouter

from .views.animais import AnimalViewSet
from .views.assistente import AssistenteView
from .views.consultas import ConsultaViewSet, LinhaConsultaViewSet
from .views.horarios import HorarioViewSet
from .views.pagamentos import PagamentoViewSet
from .views.registos import RegistoClinicoViewSet
from .views.servicos import ServicoViewSet
from .views.veterinarios import VeterinarioViewSet

router = DefaultRouter()

# --- Tiago (T2) ---
router.register("consultas", ConsultaViewSet, basename="consulta")
router.register("linhas-consulta", LinhaConsultaViewSet, basename="linhaconsulta")

# --- Tiago (T4, recurso extra) ---
router.register("registos-clinicos", RegistoClinicoViewSet, basename="registoclinico")

# --- Nuno (N1, N2, N3) ---
router.register("animais", AnimalViewSet, basename="animal")
router.register("veterinarios", VeterinarioViewSet, basename="veterinario")
router.register("servicos", ServicoViewSet, basename="servico")
router.register("pagamentos", PagamentoViewSet, basename="pagamento")
router.register("horarios", HorarioViewSet, basename="horario")

urlpatterns = [path("assistente/", AssistenteView.as_view(), name="assistente"), *router.urls]
