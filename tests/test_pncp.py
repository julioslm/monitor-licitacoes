import json
from datetime import date
from pathlib import Path

import httpx
import pytest
import respx

from monitor.pncp import PNCP, FonteIndisponivel

FIX = Path(__file__).parent / "fixtures"
URL_PROPOSTA = "https://pncp.gov.br/api/consulta/v1/contratacoes/proposta"


def ler(nome):
    return json.loads((FIX / nome).read_text(encoding="utf-8"))


@pytest.fixture
def pncp(cfg):
    cfg.pncp.modalidades = [6]
    return PNCP(cfg, sleep=lambda s: None)


@respx.mock
def test_paginacao_le_todas_as_paginas(pncp):
    def resp(request):
        pag = request.url.params["pagina"]
        return httpx.Response(200, json=ler(f"pncp_proposta_p{pag}.json"))

    rota = respx.get(URL_PROPOSTA).mock(side_effect=resp)
    itens = list(pncp.listar_abertas("MG", date(2026, 12, 31)))
    assert [c.sequencial for c in itens] == [123, 124, 125]
    assert rota.call_count == 2
    p = rota.calls[0].request.url.params
    assert p["dataFinal"] == "20261231" and p["uf"] == "MG"
    assert p["codigoModalidadeContratacao"] == "6" and p["tamanhoPagina"] == "50"


@respx.mock
def test_itera_todas_as_modalidades(cfg):
    cfg.pncp.modalidades = [6, 8]
    pncp = PNCP(cfg, sleep=lambda s: None)
    rota = respx.get(URL_PROPOSTA).mock(
        return_value=httpx.Response(200, json=ler("pncp_proposta_p2.json")))
    list(pncp.listar_abertas("MG", date(2026, 12, 31)))
    mods = [c.request.url.params["codigoModalidadeContratacao"] for c in rota.calls]
    assert mods == ["6", "8"]


@respx.mock
def test_converte_campos(pncp):
    respx.get(URL_PROPOSTA).mock(return_value=httpx.Response(200, json=ler("pncp_proposta_p2.json")))
    c = next(pncp.listar_abertas("MG", date(2026, 12, 31)))
    assert c.id_controle == "18291351000164-1-000125/2026"
    assert (c.cnpj, c.ano, c.sequencial) == ("18291351000164", 2026, 125)
    assert c.orgao == "MUNICIPIO DE DIVINOPOLIS"
    assert c.municipio_ibge == "3122306" and c.municipio_nome == "Divinópolis"
    assert c.modalidade == "Pregão - Eletrônico"
    assert c.valor_estimado == 150000.5
    assert c.data_encerramento.isoformat() == "2026-12-23T09:00:00-03:00"
    assert c.data_encerramento.utcoffset().total_seconds() == -3 * 3600
    assert c.data_abertura.isoformat() == "2026-12-20T08:00:00-03:00"
    assert c.situacao == "Divulgada no PNCP"
    assert c.link_origem == "https://comprasmunicipais.example/edital/123"
    assert c.fonte == "PNCP"


@respx.mock
def test_link_origem_fallback_pncp(pncp):
    respx.get(URL_PROPOSTA).mock(side_effect=lambda r: httpx.Response(
        200, json=ler(f"pncp_proposta_p{r.url.params['pagina']}.json")))
    itens = list(pncp.listar_abertas("MG", date(2026, 12, 31)))
    assert itens[1].link_origem == "https://pncp.gov.br/app/editais/18291351000164/2026/124"


@respx.mock
def test_pagina_vazia_204_encerra_sem_erro(pncp):
    respx.get(URL_PROPOSTA).mock(return_value=httpx.Response(204))
    assert list(pncp.listar_abertas("MG", date(2026, 12, 31))) == []


@respx.mock
def test_data_vazia_encerra_sem_erro(pncp):
    respx.get(URL_PROPOSTA).mock(return_value=httpx.Response(
        200, json={"data": [], "totalRegistros": 0, "totalPaginas": 0, "numeroPagina": 1,
                   "paginasRestantes": 0, "empty": True}))
    assert list(pncp.listar_abertas("MG", date(2026, 12, 31))) == []


@respx.mock
def test_5xx_tres_vezes_levanta_FonteIndisponivel(pncp):
    rota = respx.get(URL_PROPOSTA).mock(return_value=httpx.Response(503))
    with pytest.raises(FonteIndisponivel):
        list(pncp.listar_abertas("MG", date(2026, 12, 31)))
    assert rota.call_count == 3


@respx.mock
def test_5xx_depois_ok_recupera(pncp):
    respx.get(URL_PROPOSTA).mock(side_effect=[
        httpx.Response(500), httpx.ConnectError("x"),
        httpx.Response(200, json=ler("pncp_proposta_p2.json"))])
    assert len(list(pncp.listar_abertas("MG", date(2026, 12, 31)))) == 1


@respx.mock
def test_campo_ausente_vira_None(pncp):
    item = {"numeroControlePNCP": "18291351000164-1-000200/2026", "anoCompra": 2026,
            "sequencialCompra": 200, "orgaoEntidade": {"cnpj": "18291351000164"}}
    respx.get(URL_PROPOSTA).mock(return_value=httpx.Response(
        200, json={"data": [item], "totalPaginas": 1, "numeroPagina": 1}))
    c = next(pncp.listar_abertas("MG", date(2026, 12, 31)))
    assert c.valor_estimado is None and c.data_encerramento is None
    assert c.data_abertura is None and c.data_publicacao is None
    assert c.objeto is None or c.objeto == ""
    assert c.municipio_ibge is None


@respx.mock
def test_buscar_ok_e_404(pncp):
    base = "https://pncp.gov.br/api/consulta/v1/orgaos/18291351000164/compras/2026/123"
    respx.get(base).mock(return_value=httpx.Response(200, json=ler("pncp_compra.json")))
    c = pncp.buscar("18291351000164-1-000123/2026")
    assert c.sequencial == 123
    respx.get("https://pncp.gov.br/api/consulta/v1/orgaos/18291351000164/compras/2026/9").mock(
        return_value=httpx.Response(404))
    assert pncp.buscar("18291351000164-1-000009/2026") is None


@respx.mock
def test_listar_arquivos(pncp):
    respx.get(URL_PROPOSTA).mock(return_value=httpx.Response(200, json=ler("pncp_proposta_p2.json")))
    c = next(pncp.listar_abertas("MG", date(2026, 12, 31)))
    respx.get("https://pncp.gov.br/api/pncp/v1/orgaos/18291351000164/compras/2026/125/arquivos").mock(
        return_value=httpx.Response(200, json=ler("pncp_arquivos.json")))
    arqs = pncp.listar_arquivos(c)
    assert [a.nome for a in arqs] == ["Edital.pdf", "Termo de Referência.pdf"]
    assert arqs[0].tipo == "Edital" and arqs[0].url.startswith("https://")


def test_pausa_entre_chamadas(cfg):
    cfg.pncp.modalidades = [6]
    pausas = []
    pncp = PNCP(cfg, sleep=pausas.append)
    with respx.mock:
        respx.get(URL_PROPOSTA).mock(side_effect=lambda r: httpx.Response(
            200, json=ler(f"pncp_proposta_p{r.url.params['pagina']}.json")))
        list(pncp.listar_abertas("MG", date(2026, 12, 31)))
    assert pausas and all(p >= 0.5 for p in pausas)
