"""Avisos por email ao dono do animal: criar na transação, enviar depois do commit."""

import logging

from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from ..models import Aviso

MAX_TENTATIVAS = 5

registo = logging.getLogger("clinica.avisos")

FRASES = {
    Aviso.Tipo.MARCADA: "A consulta de {animal} ficou marcada para {quando}, com {vet}.",
    Aviso.Tipo.REAGENDADA: "A consulta de {animal} passou para {quando}, com {vet}.",
    Aviso.Tipo.CANCELADA: "A consulta de {animal} de {quando}, com {vet}, foi cancelada.",
}


def criar_aviso(consulta, tipo) -> Aviso:
    """Chamar dentro da transação que muda a consulta; a tarefa só sai no commit."""
    from ..tasks import enviar_aviso

    aviso = Aviso.objects.create(consulta=consulta, tipo=tipo, inicio=consulta.inicio)

    def enfileirar():  # função com nome: o Django usa __qualname__ para registar o erro
        enviar_aviso.delay(aviso.pk)

    # robust: com o Redis em baixo a consulta já está gravada e a resposta não pode ser 500;
    # o erro fica no log e o aviso, ainda pendente, é apanhado pela tarefa periódica
    transaction.on_commit(enfileirar, robust=True)
    return aviso


def _log(evento, aviso, nivel=logging.INFO, **extra):
    # Só ids e estados: nunca o endereço, o nome do dono ou o do animal
    dados = {"aviso_id": aviso.pk, "consulta_id": aviso.consulta_id, "tipo": aviso.tipo}
    registo.log(nivel, evento, extra={**dados, "tentativas": aviso.tentativas, **extra})


@transaction.atomic
def entregar(aviso_id) -> bool:
    """Envia o email uma vez. Devolve False se falhou e ainda vale a pena repetir.

    Idempotente: a linha fica bloqueada (SELECT ... FOR UPDATE) durante o envio, por isso
    uma segunda entrega da mesma tarefa espera, vê que já não está pendente e sai.
    """
    aviso = (
        Aviso.objects.select_for_update(of=("self",))
        .select_related("consulta__animal__dono", "consulta__veterinario")
        .get(pk=aviso_id)
    )
    if aviso.estado != Aviso.Estado.PENDENTE:
        return True
    consulta = aviso.consulta
    dono = consulta.animal.dono
    aviso.tentativas += 1
    if not dono.email:
        aviso.estado = Aviso.Estado.FALHOU
        aviso.save(update_fields=["estado", "tentativas"])
        _log("aviso_falhou", aviso, logging.WARNING, erro="sem_email")
        return True

    quando = f"{timezone.localtime(aviso.inicio):%d/%m/%Y às %H:%M}"
    frase = FRASES[aviso.tipo].format(
        animal=consulta.animal.nome, quando=quando, vet=consulta.veterinario.nome
    )
    try:
        send_mail(
            subject=f"{aviso.get_tipo_display()} · {quando}",
            message=f"Olá {dono.first_name or dono.username},\n\n{frase}\n\nA clínica",
            from_email=None,
            recipient_list=[dono.email],
        )
    except OSError as erro:  # SMTPException é um OSError, tal como timeout e ligação recusada
        esgotado = aviso.tentativas >= MAX_TENTATIVAS
        if esgotado:
            aviso.estado = Aviso.Estado.FALHOU
        aviso.save(update_fields=["estado", "tentativas"])
        nome = "aviso_falhou" if esgotado else "aviso_adiado"
        _log(nome, aviso, logging.WARNING, erro=type(erro).__name__)
        return esgotado
    aviso.estado = Aviso.Estado.ENVIADO
    aviso.enviado_em = timezone.now()
    aviso.save(update_fields=["estado", "tentativas", "enviado_em"])
    _log("aviso_enviado", aviso)
    return True
