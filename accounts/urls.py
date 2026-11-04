"""Rotas de autenticação e conta, sob /api/v1/."""

from django.urls import path
from rest_framework.routers import SimpleRouter
from rest_framework_simplejwt.views import TokenRefreshView

from .views import LoginView, LogoutView, MeView, MudarPasswordView, RegistoView, UtilizadorViewSet

# SimpleRouter: sem raiz própria (a raiz /api/v1/ é a do router da clínica)
router = SimpleRouter()
router.register("utilizadores", UtilizadorViewSet, basename="utilizador")

urlpatterns = [
    path("auth/token/", LoginView.as_view(), name="token"),
    path("auth/token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("auth/logout/", LogoutView.as_view(), name="logout"),
    path("auth/registo/", RegistoView.as_view(), name="registo"),
    path("me/", MeView.as_view(), name="me"),
    path("me/password/", MudarPasswordView.as_view(), name="me-password"),
    *router.urls,
]
