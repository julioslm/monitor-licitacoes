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
    ("Construção de planeta de lazer", set()),
    ("Análise de solo e águas subterrâneas do aterro", {"ambiental"}),
    ("Execução de rede de esgoto e obras de pavimentação", set()),
])
def test_classificar(objeto, esperado, cfg):
    assert classificar(objeto, cfg) == esperado
