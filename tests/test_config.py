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


def test_termos_fortes_carregados_e_default():
    from monitor.config import Config
    c = carregar_config()
    assert "análise de água" in c.termos_fortes and "potabilidade" in c.termos_fortes
    padrao = Config.model_fields["termos_fortes"].default_factory()
    assert "análise de água" in padrao and "Portaria GM/MS 888" in padrao
