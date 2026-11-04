"""Operações de domínio do catálogo de serviços."""

from django.db.models.deletion import ProtectedError

from core.exceptions import Conflito

from ..models import Servico


def apagar_servico(servico: Servico) -> None:
    """Só apaga serviços que nunca tenham sido usados numa linha de consulta."""
    if servico.linhas.exists():
        raise Conflito("O serviço já foi usado; desative-o em vez de o apagar.")
    try:
        servico.delete()
    except ProtectedError as exc:
        raise Conflito("O serviço já foi usado; desative-o em vez de o apagar.") from exc
