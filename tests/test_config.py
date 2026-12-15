from monitor.config import carregar_config, carregar_perfil


def test_config_valores_base():
    c = carregar_config()
    assert c.uf == "MG" and c.raio_km == 200
    assert c.centro.codigo_ibge == "3122306"
    assert set(c.palavras) == {"agua", "licenciamento", "ambiental"}
    assert "água mineral" in c.exclusoes
    assert c.ia_modelo and c.perfil_laboratorio


def test_perfil_labplan():
    p = carregar_perfil()
    assert "monitoramento de efluentes líquidos" in p.servicos
    assert p.acreditacoes == [] and p.equipamentos == []
