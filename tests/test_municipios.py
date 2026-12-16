from monitor.municipios import carregar_municipios, haversine_km


def test_divinopolis_distancia_zero():
    m = carregar_municipios()
    assert m["3122306"].dist_km == 0


def test_cidades_foco_estao_no_raio():
    nomes = {x.nome for x in carregar_municipios(200).values()}
    assert {"Oliveira", "Bambuí", "São Tiago", "Itaúna", "Formiga"} <= nomes


def test_fora_do_raio_e_fora_de_mg():
    nomes = {x.nome for x in carregar_municipios(250).values()}
    assert "Uberlândia" not in nomes and "Montes Claros" not in nomes
    assert "Juiz de Fora" in nomes  # 241 km


def test_raio_filtra_na_carga():
    todos = carregar_municipios()
    assert len(todos) == 853  # todos os municípios de MG
    assert len(carregar_municipios(200)) < len(carregar_municipios(250)) < len(todos)
    assert "Juiz de Fora" not in {x.nome for x in carregar_municipios(200).values()}


def test_haversine_conhecido():
    assert 55 < haversine_km(-20.1446, -44.8912, -20.6967, -44.8290) < 70  # Oliveira
