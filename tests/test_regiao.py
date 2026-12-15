from monitor.modelos import Contratacao
from monitor.municipios import carregar_municipios
from monitor.regiao import na_regiao

MUNS = carregar_municipios()


def _c(ibge, nome, objeto="Monitoramento de qualidade da água"):
    return Contratacao(
        id_controle="x", cnpj="1", ano=2026, sequencial=1,
        municipio_ibge=ibge, municipio_nome=nome, objeto=objeto,
    )


def test_orgao_no_raio():
    loc = na_regiao(_c("3145604", "Oliveira"), "", MUNS)
    assert loc is not None and loc.regional is False
    assert loc.municipio_nome == "Oliveira"
    assert 55 < loc.dist_km < 70


def test_orgao_fora_do_raio_cita_cidade():
    c = _c("3136702", "Juiz de Fora", "Coleta de amostras em São Tiago/MG")
    loc = na_regiao(c, "", MUNS)
    assert loc.regional is True
    assert loc.dist_km == MUNS["3165008"].dist_km


def test_cita_menor_distancia_e_texto_extra():
    c = _c("3136702", "Juiz de Fora", "Serviços em Pará de Minas")
    loc = na_regiao(c, "e também em São Tiago", MUNS)
    assert loc.regional and loc.dist_km == MUNS["3147105"].dist_km


def test_citacao_sem_acento_e_caixa():
    c = _c("3170206", "Uberlândia", "ETE em PARA DE MINAS")
    assert na_regiao(c, "", MUNS).regional is True


def test_fora_da_regiao():
    assert na_regiao(_c("3170206", "Uberlândia"), "", MUNS) is None


def test_palavra_inteira():
    c = _c("3170206", "Uberlândia", "Programa de arcosamento")
    assert na_regiao(c, "", MUNS) is None


def test_nome_curto_exige_contexto():
    c = _c("3170206", "Uberlândia", "Instalação de luz e fama de equipamentos")
    assert na_regiao(c, "", MUNS) is None
    c2 = _c("3170206", "Uberlândia", "Obras no município de Luz")
    assert na_regiao(c2, "", MUNS).regional is True
    c3 = _c("3170206", "Uberlândia", "Coleta em Luz/MG")
    assert na_regiao(c3, "", MUNS).regional is True
    c4 = _c("3170206", "Uberlândia", "Coleta em Luz - MG")
    assert na_regiao(c4, "", MUNS).regional is True


def test_sem_codigo_ibge_usa_citacao():
    c = _c(None, None, "Análises em São Tiago")
    assert na_regiao(c, "", MUNS).regional is True
