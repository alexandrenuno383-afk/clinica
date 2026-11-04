"""Erros RFC 9457: type, title, status, detail, instance (e errors nos 400)."""

import pytest
from rest_framework import serializers
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from core.exceptions import Conflito

factory = APIRequestFactory()


class _Corpo(serializers.Serializer):
    nome = serializers.CharField()


class _Vista(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        _Corpo(data=request.data).is_valid(raise_exception=True)

    def put(self, request):
        raise Conflito("Já está realizada.")


class _Fechada(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return None


def _render(response):
    response.render()
    return response


def test_400_tem_errors_por_campo():
    r = _render(_Vista.as_view()(factory.post("/api/v1/x/", {}, format="json")))
    assert r.status_code == 400
    assert r["Content-Type"] == "application/problem+json"
    body = r.data
    assert body["status"] == 400
    assert body["title"] == "Bad Request"
    assert body["instance"] == "/api/v1/x/"
    assert "nome" in body["errors"]


def test_409_tem_detail_da_excecao():
    r = _render(_Vista.as_view()(factory.put("/api/v1/x/")))
    assert r.status_code == 409
    assert r.data == {
        "type": "about:blank",
        "title": "Conflict",
        "status": 409,
        "detail": "Já está realizada.",
        "instance": "/api/v1/x/",
    }


@pytest.mark.django_db
def test_401_sem_autenticacao_e_problem_json():
    r = _render(_Fechada.as_view()(factory.get("/api/v1/y/")))
    assert r.status_code == 401
    assert r["Content-Type"] == "application/problem+json"
    assert r.data["title"] == "Unauthorized"
