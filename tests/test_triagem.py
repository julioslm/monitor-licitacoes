import pytest

from monitor.triagem import classificar


@pytest.mark.parametrize("objeto,esperado", [
    ("Contratação de laboratório para análises de efluentes da ETE", {"agua"}),
    ("Serviços de análise de potabilidade conforme Portaria GM/MS 888/2021", {"agua"}),
    ("Monitoramento da qualidade do ar e ruído ambiental", {"ambiental"}),
    ("Elaboração de RCA/PCA para licenciamento ambiental (LAS) do aterro", {"licenciamento"}),
    ("Aquisição de água mineral em garrafão de 20 litros", set()),
    ("Locação de caminhão-pipa para abastecimento", set()),
    ("ANÁLISES DE ÁGUA BRUTA E TRATADA", {"agua"}),
    ("Aquisição de carro", set()),
    ("Análise de solo e águas subterrâneas do aterro", {"ambiental"}),
    ("Execução de rede de esgoto e obras de pavimentação", set()),
])
def test_classificar(objeto, esperado, cfg):
    assert classificar(objeto, cfg) == esperado


@pytest.mark.parametrize("objeto,categoria", [
    ("Monitoramento de qualidade do ar e ruído durante a obra de duplicação", "ambiental"),
    ("Licenciamento ambiental para construção de aterro sanitário", "licenciamento"),
    ("Análises de efluentes da obra de ampliação da ETE", "agua"),
    ("Efluentes da ETE", "agua"),
])
def test_nao_descarta_relevantes_com_obra(objeto, categoria, cfg):
    assert categoria in classificar(objeto, cfg)


def test_sigla_minuscula_nao_casa(cfg):
    assert classificar("estação de tratamento ete", cfg) == set()
    assert classificar("planeta", cfg) == set()
    assert classificar("Construção de rede de água", cfg) == set()


@pytest.mark.parametrize("objeto,categoria", [
    ("coleta e análise de água na rede de distribuição conforme Portaria GM/MS 888", "agua"),
    ("Monitoramento ambiental das obras de pavimentação", "ambiental"),
    ("análise de água do hidrômetro de entrada", "agua"),
])
def test_termo_forte_vence_exclusao(objeto, categoria, cfg):
    assert categoria in classificar(objeto, cfg)


def test_termos_fortes_default_vazio_mantem_exclusao(cfg):
    sem_fortes = cfg.model_copy(update={"termos_fortes": []})
    assert classificar("Monitoramento ambiental das obras de pavimentação", sem_fortes) == set()
