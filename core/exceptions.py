"""Erros da API no formato RFC 9457 (Problem Details for HTTP APIs).

Todas as respostas de erro do DRF passam por `problem_details_handler` e saem como
`application/problem+json`:

    {"type": "about:blank", "title": "Conflict", "status": 409,
     "detail": "...", "instance": "/api/v1/consultas/7/realizar/"}

Nos 400 acrescenta-se `errors`, com as mensagens por campo (extensão permitida
pela RFC), para a SPA as mostrar junto de cada campo do formulário.
"""

from http import HTTPStatus

from rest_framework.exceptions import APIException, ValidationError
from rest_framework.views import exception_handler

PROBLEM_JSON = "application/problem+json"


class Conflito(APIException):
    """O recurso não está num estado que permita a operação (HTTP 409).

    Ex.: realizar uma consulta já realizada, marcar num horário ocupado, pagar duas vezes.
    """

    status_code = 409
    default_detail = "O recurso não está num estado que permita esta operação."
    default_code = "conflict"


def problem_details_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        # Erro não previsto (500): o Django trata-o, sem expor detalhes em produção
        return None

    status = response.status_code
    body = {
        "type": "about:blank",
        "title": HTTPStatus(status).phrase,
        "status": status,
        "instance": context["request"].path,
    }
    if isinstance(exc, ValidationError):
        body["detail"] = "Os dados enviados não são válidos."
        data = response.data
        body["errors"] = data if isinstance(data, dict) else {"non_field_errors": data}
    else:
        data = response.data
        body["detail"] = data.get("detail", str(exc)) if isinstance(data, dict) else str(exc)

    response.data = body
    response.content_type = PROBLEM_JSON
    return response
