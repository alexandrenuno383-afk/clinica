"""M3, ponto 2 — avisos por email: on_commit, idempotência, falhas e quem os vê."""

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from smtplib import SMTPServerDisconnected

import pytest
from django.db import connection, transaction
from django.utils import timezone
from kombu.exceptions import OperationalError as BrokerEmBaixo

from clinica.factories import (
    AnimalFactory,
    ConsultaFactory,
    ServicoFactory,
    VeterinarioFactory,
    proximo_horario,
)
from clinica.models import Aviso, Consulta
from clinica.services.avisos import MAX_TENTATIVAS, criar_aviso
from clinica.services.consultas import alterar_consulta, cancelar_consulta
from clinica.tasks import enviar_aviso, reenfileirar_avisos_pendentes
from core.logs import JsonFormatter

pytestmark = pytest.mark.django_db

ENVIO = "clinica.services.avisos.send_mail"


def _aviso(**kwargs):
    consulta = kwargs.pop("consulta", None) or ConsultaFactory()
    return Aviso.objects.create(consulta=consulta, tipo="marcada", inicio=consulta.inicio, **kwargs)


def _smtp_em_baixo(*args, **kwargs):
    raise SMTPServerDisconnected("ligação perdida")


def test_marcar_na_api_envia_um_email_ao_dono_so_depois_do_commit(
    actors, as_, mailoutbox, django_capture_on_commit_callbacks
):
    animal = AnimalFactory(dono=actors["cliente"], nome="Bobi")
    corpo = {
        "animal": animal.pk,
        "veterinario": VeterinarioFactory().pk,
        "inicio": proximo_horario(3).isoformat(),
        "linhas": [{"servico": ServicoFactory().pk}],
    }
    with django_capture_on_commit_callbacks() as callbacks:
        resposta = as_(actors["cliente"]).post("/api/v1/consultas/", corpo, format="json")
        assert resposta.status_code == 201, resposta.data
        assert mailoutbox == []
    aviso = Aviso.objects.get(consulta=resposta.data["id"])
    assert aviso.estado == Aviso.Estado.PENDENTE

    for callback in callbacks:
        callback()

    aviso.refresh_from_db()
    assert aviso.estado == Aviso.Estado.ENVIADO and aviso.enviado_em
    [email] = mailoutbox
    assert email.to == [actors["cliente"].email]
    assert "Bobi" in email.body and "10:00" in email.body


def test_transacao_desfeita_nao_deixa_aviso_nem_email(
    mailoutbox, django_capture_on_commit_callbacks
):
    consulta = ConsultaFactory()
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        with pytest.raises(RuntimeError), transaction.atomic():
            criar_aviso(consulta, Aviso.Tipo.MARCADA)
            raise RuntimeError
    assert callbacks == [] and mailoutbox == [] and not Aviso.objects.exists()


def test_a_mesma_tarefa_duas_vezes_envia_um_so_email(mailoutbox):
    aviso = _aviso()
    enviar_aviso.delay(aviso.pk)
    enviar_aviso.delay(aviso.pk)
    assert len(mailoutbox) == 1


@pytest.mark.django_db(transaction=True)
def test_dois_workers_em_simultaneo_enviam_um_so_email(mailoutbox):
    aviso = _aviso()

    def correr(_):
        try:
            enviar_aviso.delay(aviso.pk)
        finally:
            connection.close()

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(correr, range(2)))
    aviso.refresh_from_db()
    assert len(mailoutbox) == 1 and aviso.tentativas == 1


def test_smtp_em_baixo_repete_e_acaba_em_falhou(monkeypatch, mailoutbox):
    aviso = _aviso()
    monkeypatch.setattr(ENVIO, _smtp_em_baixo)
    enviar_aviso.delay(aviso.pk)  # em modo eager as repetições correm logo
    aviso.refresh_from_db()
    assert (aviso.estado, aviso.tentativas) == (Aviso.Estado.FALHOU, MAX_TENTATIVAS)
    assert mailoutbox == []


def test_dono_sem_email_falha_sem_repetir():
    aviso = _aviso(consulta=ConsultaFactory(animal__dono__email=""))
    enviar_aviso.delay(aviso.pk)
    aviso.refresh_from_db()
    assert (aviso.estado, aviso.tentativas) == (Aviso.Estado.FALHOU, 1)


def test_redis_em_baixo_nao_estraga_o_pedido_e_o_aviso_e_recuperado(
    monkeypatch, mailoutbox, django_capture_on_commit_callbacks
):
    consulta = ConsultaFactory()

    def sem_broker(*args, **kwargs):
        raise BrokerEmBaixo("redis em baixo")

    with monkeypatch.context() as m:
        m.setattr(enviar_aviso, "delay", sem_broker)
        with django_capture_on_commit_callbacks(execute=True):
            cancelar_consulta(consulta, user=consulta.animal.dono)
    aviso = Aviso.objects.get()
    assert aviso.estado == Aviso.Estado.PENDENTE

    reenfileirar_avisos_pendentes()  # ainda é recente: a tarefa normal pode estar a caminho
    assert mailoutbox == []
    Aviso.objects.update(criado_em=timezone.now() - timedelta(minutes=6))
    reenfileirar_avisos_pendentes()
    assert len(mailoutbox) == 1


def test_reagendar_e_cancelar_avisam_mudar_o_motivo_nao():
    consulta = ConsultaFactory()
    dono = consulta.animal.dono
    alterar_consulta(consulta, user=dono, motivo="Tosse")
    assert not Aviso.objects.exists()
    nova = proximo_horario(20)
    alterar_consulta(consulta, user=dono, inicio=nova)
    cancelar_consulta(consulta, user=dono)
    assert list(Aviso.objects.order_by("id").values_list("tipo", "inicio")) == [
        ("reagendada", nova),
        ("cancelada", nova),
    ]


def test_o_log_do_aviso_nao_tem_dados_pessoais(caplog):
    aviso = _aviso(consulta=ConsultaFactory(animal__nome="Bobi"))
    dono = aviso.consulta.animal.dono
    with caplog.at_level(logging.INFO, logger="clinica.avisos"):
        enviar_aviso.delay(aviso.pk)
    [linha] = [r for r in caplog.records if r.name == "clinica.avisos"]
    texto = JsonFormatter().format(linha)
    assert json.loads(texto)["event"] == "aviso_enviado"
    for pessoal in ("Bobi", dono.email, dono.username):
        assert pessoal not in texto


def test_so_quem_ve_a_consulta_ve_os_avisos(actors, as_):
    consulta = ConsultaFactory(
        animal__dono=actors["cliente"],
        veterinario=actors["veterinario"].veterinario,
        estado=Consulta.Estado.MARCADA,
    )
    _aviso(consulta=consulta)
    url = f"/api/v1/consultas/{consulta.pk}/avisos/"
    esperado = {
        "anon": 401,
        "cliente": 200,
        "outro_cliente": 404,
        "veterinario": 200,
        "outro_veterinario": 404,
        "gestor": 200,
    }
    assert {quem: as_(actors[quem]).get(url).status_code for quem in esperado} == esperado
    [aviso] = as_(actors["cliente"]).get(url).data
    assert set(aviso) == {"id", "tipo", "inicio", "estado", "criado_em", "enviado_em"}
    assert as_(actors["gestor"]).post(url).status_code == 405
