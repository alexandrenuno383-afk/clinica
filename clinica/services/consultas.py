"""Regras de negócio das consultas: marcar (com linhas), reagendar, realizar e cancelar.

Todas as funções que mudam estado correm numa transação e bloqueiam a consulta com
SELECT ... FOR UPDATE, para que dois pedidos em simultâneo não façam a mesma
transição duas vezes (o segundo vê o estado já mudado e recebe 409).
"""

import logging
from datetime import time, timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.exceptions import Conflito

from ..models import Aviso, Consulta, LinhaConsulta, Servico
from ..permissions import CLIENTE, GESTOR, papel
from .avisos import criar_aviso
from .horarios import veterinario_tem_horario

ABERTURA = time(9, 0)
ULTIMA_MARCACAO = time(18, 30)  # o último bloco de 30 min acaba às 19h
BLOCO_MIN = 30
ANTECEDENCIA = timedelta(hours=24)  # para o dono cancelar ou reagendar

HORARIO_OCUPADO = "O veterinário já tem uma consulta marcada nesse horário."

# Ficha 06 (opção B): eventos de negócio como linhas de log estruturado (JSON com LOG_JSON)
eventos = logging.getLogger("clinica.eventos")


def validar_inicio(inicio):
    """Futuro, entre as 9h e as 19h de Lisboa, em blocos de 30 minutos.

    A base de dados guarda UTC; a regra é sobre a hora local, por isso converte-se
    com timezone.localtime (no verão, 09:00 em Lisboa são 08:00 UTC).
    """
    if inicio <= timezone.now():
        raise ValidationError({"inicio": "A consulta tem de ser marcada para o futuro."})
    local = timezone.localtime(inicio)
    if local.minute % BLOCO_MIN or local.second or local.microsecond:
        raise ValidationError({"inicio": "As consultas começam em blocos de 30 minutos."})
    if not ABERTURA <= local.time() <= ULTIMA_MARCACAO:
        raise ValidationError({"inicio": "O horário da clínica é das 9h às 19h."})


def _validar_veterinario(veterinario):
    if not veterinario.ativo:
        raise ValidationError({"veterinario": "Este veterinário não está ativo."})


def _validar_animal(animal, user):
    # Defesa em profundidade: o serializer já só oferece os animais do cliente
    if papel(user) != GESTOR and animal.dono_id != user.pk:
        raise ValidationError({"animal": "Animal inválido."})
    if animal.arquivado:
        raise ValidationError({"animal": "Este animal está arquivado."})


def _faltam_24h(consulta):
    return consulta.inicio - timezone.now() >= ANTECEDENCIA


def _gravar(consulta, **kwargs):
    """Grava a consulta; a UniqueConstraint parcial do horário vira 409.

    Não há um "SELECT existe?" antes: só a constraint é segura com dois pedidos
    em simultâneo.
    """
    try:
        with transaction.atomic():  # savepoint: o erro não estraga a transação de fora
            consulta.save(**kwargs)
    except IntegrityError as erro:
        raise Conflito(HORARIO_OCUPADO) from erro


@transaction.atomic
def criar_consulta(*, user, animal, veterinario, inicio, linhas, motivo=""):
    """Marca uma consulta com as suas linhas, tudo ou nada.

    `linhas` é uma lista de {"servico": Servico, "quantidade": int}. A consulta é
    gravada primeiro e as linhas a seguir; se uma linha for inválida, a exceção
    desfaz a transação e não fica nada criado (nem a consulta, nem as outras linhas).
    """
    _validar_animal(animal, user)
    _validar_veterinario(veterinario)
    validar_inicio(inicio)
    if not veterinario_tem_horario(veterinario, inicio):
        raise ValidationError({"inicio": "O veterinário não está disponível nesse horário."})
    if not linhas:
        raise ValidationError({"linhas": "A consulta tem de ter pelo menos um serviço."})

    consulta = Consulta(
        animal=animal, veterinario=veterinario, inicio=inicio, motivo=motivo, criada_por=user
    )
    _gravar(consulta)

    # Bloqueia os serviços: o preço copiado é o que está no catálogo neste instante
    ids = [linha["servico"].pk for linha in linhas]
    servicos = Servico.objects.select_for_update().in_bulk(ids)
    erros, vistos = [], set()
    for linha in linhas:
        servico = servicos[linha["servico"].pk]
        erro = {}
        if not servico.ativo:
            erro["servico"] = [f"O serviço {servico.codigo} não está ativo."]
        elif servico.pk in vistos:
            erro["servico"] = [f"O serviço {servico.codigo} está repetido."]
        if linha["quantidade"] <= 0:
            erro["quantidade"] = ["A quantidade tem de ser positiva."]
        erros.append(erro)
        vistos.add(servico.pk)
        if not erro:
            LinhaConsulta.objects.create(
                consulta=consulta,
                servico=servico,
                quantidade=linha["quantidade"],
                preco_unitario=servico.preco,
            )
    if any(erros):
        # Erros por linha, na mesma posição do pedido: {"linhas": [{}, {"servico": [...]}]}
        raise ValidationError({"linhas": erros})

    # Só depois do COMMIT: se a transação for desfeita (erro numa linha, horário ocupado),
    # o evento não sai — o log nunca conta uma consulta que não existe.
    # Só ids e valores de poucos tipos: nunca nomes, emails, moradas, NIF ou tokens.
    dados = {
        "consulta_id": consulta.pk,
        "estado": consulta.estado,
        "veterinario_id": veterinario.pk,
        "user_id": user.pk,
        "linhas": len(linhas),
    }
    transaction.on_commit(lambda: eventos.info("consulta_marcada", extra=dados))
    criar_aviso(consulta, Aviso.Tipo.MARCADA)
    return consulta


def _bloquear(consulta):
    return Consulta.objects.select_for_update().select_related("veterinario").get(pk=consulta.pk)


@transaction.atomic
def alterar_consulta(consulta, *, user, inicio=None, motivo=None, veterinario=None):
    """PATCH: reagendar (`inicio`), corrigir o `motivo` e, só o gestor, mudar o `veterinario`."""
    consulta = _bloquear(consulta)
    p = papel(user)
    if consulta.estado != Consulta.Estado.MARCADA:
        raise Conflito(f"A consulta está {consulta.estado}; só se alteram consultas marcadas.")
    antes = (consulta.inicio, consulta.veterinario_id)
    if veterinario is not None and veterinario.pk != consulta.veterinario_id:
        if p != GESTOR:
            raise PermissionDenied("Só o gestor muda o veterinário de uma consulta.")
        _validar_veterinario(veterinario)
        consulta.veterinario = veterinario
    if inicio is not None and inicio != consulta.inicio:
        if p == CLIENTE and not _faltam_24h(consulta):
            raise ValidationError({"inicio": "Só se reagenda com pelo menos 24 h de antecedência."})
        validar_inicio(inicio)
        consulta.inicio = inicio
    # Mudar a hora ou o veterinário tem de respeitar o horário semanal, como ao marcar
    reagendada = (consulta.inicio, consulta.veterinario_id) != antes
    if reagendada and not veterinario_tem_horario(consulta.veterinario, consulta.inicio):
        raise ValidationError({"inicio": "O veterinário não está disponível nesse horário."})
    if motivo is not None:
        consulta.motivo = motivo
    _gravar(consulta)
    if reagendada:
        criar_aviso(consulta, Aviso.Tipo.REAGENDADA)
    return consulta


@transaction.atomic
def realizar_consulta(consulta):
    """marcada → realizada (o veterinário da consulta ou o gestor; ver a permissão)."""
    consulta = _bloquear(consulta)
    if consulta.estado != Consulta.Estado.MARCADA:
        raise Conflito(f"A consulta está {consulta.estado}; só se realizam consultas marcadas.")
    consulta.estado = Consulta.Estado.REALIZADA
    consulta.save(update_fields=["estado", "atualizado_em"])
    return consulta


@transaction.atomic
def cancelar_consulta(consulta, *, user):
    """marcada → cancelada. O dono só com ≥ 24 h; o veterinário e o gestor sempre."""
    consulta = _bloquear(consulta)
    if consulta.estado != Consulta.Estado.MARCADA:
        raise Conflito(f"A consulta está {consulta.estado}; só se cancelam consultas marcadas.")
    if papel(user) == CLIENTE and not _faltam_24h(consulta):
        raise ValidationError({"inicio": "Só se cancela com pelo menos 24 h de antecedência."})
    consulta.estado = Consulta.Estado.CANCELADA
    consulta.save(update_fields=["estado", "atualizado_em"])
    criar_aviso(consulta, Aviso.Tipo.CANCELADA)
    return consulta
