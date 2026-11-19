"""Regras de acesso e operações da API de animais."""

from clinica.factories import AnimalFactory, ConsultaFactory


def test_lista_de_animais_nao_faz_n_mais_1(actors, as_, django_assert_num_queries):
    AnimalFactory.create_batch(5, dono=actors["cliente"])
    with django_assert_num_queries(3):
        resposta = as_(actors["cliente"]).get("/api/v1/animais/")
    assert resposta.status_code == 200


def test_cliente_nao_ve_animal_de_outro_cliente(actors, as_):
    animal = AnimalFactory(dono=actors["outro_cliente"])
    resposta = as_(actors["cliente"]).get(f"/api/v1/animais/{animal.pk}/")
    assert resposta.status_code == 404


def test_cliente_nao_consegue_mudar_dono(actors, as_):
    animal = AnimalFactory(dono=actors["cliente"])
    resposta = as_(actors["cliente"]).patch(
        f"/api/v1/animais/{animal.pk}/", {"dono": actors["outro_cliente"].pk}, format="json"
    )
    animal.refresh_from_db()
    assert resposta.status_code == 200
    assert animal.dono_id == actors["cliente"].pk


def test_cliente_cria_animal_com_dono_do_token(actors, as_):
    resposta = as_(actors["cliente"]).post(
        "/api/v1/animais/", {"nome": "Luna", "especie": "gato"}, format="json"
    )
    assert resposta.status_code == 201
    assert resposta.data["dono"] == actors["cliente"].pk


def test_gestor_cria_animal_para_um_cliente(actors, as_):
    resposta = as_(actors["gestor"]).post(
        "/api/v1/animais/",
        {"dono": actors["cliente"].pk, "nome": "Luna", "especie": "gato"},
        format="json",
    )
    assert resposta.status_code == 201
    assert resposta.data["dono"] == actors["cliente"].pk


def test_delete_com_consultas_da_409(actors, as_):
    animal = AnimalFactory(dono=actors["cliente"])
    ConsultaFactory(animal=animal)
    resposta = as_(actors["cliente"]).delete(f"/api/v1/animais/{animal.pk}/")
    assert resposta.status_code == 409
    assert animal.__class__.objects.filter(pk=animal.pk).exists()


def test_cliente_pode_arquivar_animal(actors, as_):
    animal = AnimalFactory(dono=actors["cliente"])
    resposta = as_(actors["cliente"]).post(f"/api/v1/animais/{animal.pk}/arquivar/")
    animal.refresh_from_db()
    assert resposta.status_code == 200
    assert animal.arquivado is True


def test_veterinario_so_lista_animais_das_suas_consultas(actors, as_):
    proprio = AnimalFactory(dono=actors["cliente"])
    ConsultaFactory(animal=proprio, veterinario=actors["veterinario"].veterinario)
    alheio = AnimalFactory(dono=actors["cliente"])
    ConsultaFactory(animal=alheio, veterinario=actors["outro_veterinario"].veterinario)
    resposta = as_(actors["veterinario"]).get("/api/v1/animais/")
    assert resposta.status_code == 200
    assert [item["id"] for item in resposta.data["results"]] == [proprio.pk]


def test_gestor_pode_mudar_dono(actors, as_):
    animal = AnimalFactory(dono=actors["cliente"])
    resposta = as_(actors["gestor"]).patch(
        f"/api/v1/animais/{animal.pk}/", {"dono": actors["outro_cliente"].pk}, format="json"
    )
    animal.refresh_from_db()
    assert resposta.status_code == 200
    assert animal.dono_id == actors["outro_cliente"].pk
