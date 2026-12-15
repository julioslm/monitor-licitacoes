from monitor.municipios import carregar_municipios, haversine_km


def test_divinopolis_distancia_zero():
    m = carregar_municipios()
    assert m["3122306"].dist_km == 0


def test_cidades_foco_estao_no_raio():
    nomes = {x.nome for x in carregar_municipios().values()}
    assert {"Oliveira", "Bambuí", "São Tiago", "Itaúna", "Formiga"} <= nomes


def test_fora_do_raio_e_fora_de_mg():
    nomes = {x.nome for x in carregar_municipios().values()}
    assert "Uberlândia" not in nomes and "Montes Claros" not in nomes


def test_haversine_conhecido():
    assert 55 < haversine_km(-20.1446, -44.8912, -20.6967, -44.8290) < 70  # Oliveira
