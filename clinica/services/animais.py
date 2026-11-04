"""Operações de domínio dos animais."""

from django.db import IntegrityError, transaction

from core.exceptions import Conflito

from ..models import Animal


def arquivar_animal(animal: Animal) -> Animal:
    """Marca um animal como arquivado sem apagar o histórico associado."""
    if not animal.arquivado:
        animal.arquivado = True
        animal.save(update_fields=["arquivado"])
    return animal


def apagar_animal(animal: Animal) -> None:
    """Apaga apenas animais sem consultas; o histórico clínico nunca se apaga."""
    if animal.consultas.exists():
        raise Conflito("Um animal com consultas não pode ser apagado; arquive-o.")
    try:
        with transaction.atomic():
            animal.delete()
    except IntegrityError as exc:
        raise Conflito(
            "Um animal com histórico associado não pode ser apagado; arquive-o."
        ) from exc
