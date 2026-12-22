"""Tarefas Celery da clínica (M3). A regra está em services/avisos.py; aqui só a fila."""

from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .models import Aviso
from .services.avisos import MAX_TENTATIVAS, entregar

ESPERA_PENDENTES = timedelta(minutes=5)


@shared_task(bind=True, max_retries=MAX_TENTATIVAS)
def enviar_aviso(self, aviso_id):
    """Recebe só o id: o estado lê-se da base de dados quando a tarefa corre."""
    if not entregar(aviso_id):
        raise self.retry(countdown=5 * 2**self.request.retries)  # 5, 10, 20, 40 s


@shared_task
def reenfileirar_avisos_pendentes():
    """Recupera avisos cuja tarefa se perdeu (Redis em baixo no commit, por exemplo)."""
    limite = timezone.now() - ESPERA_PENDENTES
    pendentes = Aviso.objects.filter(estado=Aviso.Estado.PENDENTE, criado_em__lt=limite)
    for pk in pendentes.order_by("criado_em").values_list("pk", flat=True)[:500]:
        enviar_aviso.delay(pk)
