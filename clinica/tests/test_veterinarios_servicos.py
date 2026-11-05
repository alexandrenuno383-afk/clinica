"""Regras da API de veterinários e do catálogo de serviços."""

from clinica.factories import (
    ConsultaFactory,
    LinhaConsultaFactory,
    ServicoFactory,
    VeterinarioFactory,
)
from clinica.models import Servico, Veterinario

VETS = "/api/v1/veterinarios/"
SERVICOS = "/api/v1/servicos/"


def test_cliente_recebe_so_campos_publicos(actors, as_):
    vet = actors["veterinario"].veterinario
    resposta = as_(actors["cliente"]).get(f"{VETS}{vet.pk}/")
    assert resposta.status_code == 200
    assert set(resposta.data) == {"id", "nome", "especialidade", "ativo"}


def test_veterinario_edita_os_seus_dados_sem_mudar_especialidade_ou_ativo(actors, as_):
    vet = actors["veterinario"].veterinario
    resposta = as_(actors["veterinario"]).patch(
        f"{VETS}{vet.pk}/",
        {"telefone": "210000000", "especialidade": "cirurgia", "ativo": False},
        format="json",
    )
    vet.refresh_from_db()
    assert resposta.status_code == 200
    assert vet.telefone == "210000000"
    assert vet.especialidade == Veterinario.Especialidade.GERAL and vet.ativo


def test_gestor_cria_utilizador_grupo_e_perfil(actors, as_):
    resposta = as_(actors["gestor"]).post(
        VETS,
        {
            "username": "nova.vet",
            "email": "nova@example.com",
            "password": "palavra-passe-segura",
            "nome": "Dra. Nova",
            "especialidade": "geral",
            "cedula": "OMV-NOVA",
            "telefone": "210000001",
        },
        format="json",
    )
    assert resposta.status_code == 201, resposta.data
    vet = Veterinario.objects.get(pk=resposta.data["id"])
    assert vet.user.groups.filter(name="veterinarios").exists()
    assert vet.user.check_password("palavra-passe-segura")


def test_gestor_desativa_veterinario_e_conta(actors, as_):
    vet = actors["veterinario"].veterinario
    resposta = as_(actors["gestor"]).post(f"{VETS}{vet.pk}/desativar/")
    vet.refresh_from_db()
    vet.user.refresh_from_db()
    assert resposta.status_code == 200
    assert not vet.ativo and not vet.user.is_active


def test_servico_usado_nao_pode_ser_apagado(actors, as_):
    consulta = ConsultaFactory(animal__dono=actors["cliente"])
    servico = ServicoFactory()
    LinhaConsultaFactory(consulta=consulta, servico=servico)
    resposta = as_(actors["gestor"]).delete(f"{SERVICOS}{servico.pk}/")
    assert resposta.status_code == 409
    assert Servico.objects.filter(pk=servico.pk).exists()


def test_cliente_e_veterinario_so_veem_servicos_ativos(actors, as_):
    ativo = ServicoFactory()
    inativo = ServicoFactory(ativo=False)
    for ator in (actors["cliente"], actors["veterinario"]):
        resposta = as_(ator).get(SERVICOS)
        ids = {item["id"] for item in resposta.data["results"]}
        assert ativo.pk in ids and inativo.pk not in ids


def test_gestor_edita_perfil_e_especialidade_mas_nao_o_ativo(actors, as_):
    vet = actors["veterinario"].veterinario
    resposta = as_(actors["gestor"]).patch(
        f"{VETS}{vet.pk}/",
        {"telefone": "220000000", "especialidade": "cirurgia", "ativo": False},
        format="json",
    )
    vet.refresh_from_db()
    assert resposta.status_code == 200
    assert vet.telefone == "220000000"
    assert vet.especialidade == Veterinario.Especialidade.CIRURGIA
    assert vet.ativo  # desativa-se pela ação, não por PATCH


def test_veterinario_nao_edita_perfil_de_outro(actors, as_):
    outro = VeterinarioFactory()
    resposta = as_(actors["veterinario"]).patch(
        f"{VETS}{outro.pk}/", {"telefone": "999"}, format="json"
    )
    assert resposta.status_code == 404
