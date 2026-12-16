from datetime import datetime
from pathlib import Path

import httpx
import pytest
import respx

from monitor import jobs
from monitor.config import CopasaConfig, carregar_config
from monitor.copasa import FonteCOPASA
from monitor.pncp import FonteIndisponivel
from monitor.prazos import BRT
from monitor.repo import FakeRepo
from tests.test_jobs import deps, ia  # noqa: F401 (ia é fixture)

HTML = (Path(__file__).parent / "fixtures" / "copasa_lista.html").read_text(encoding="utf-8")
URL = "https://www.copasa.com.br/licitacoes/abertas"


def fonte(url=URL) -> FonteCOPASA:
    return FonteCOPASA(CopasaConfig(ativo=True, url=url), pausa=0)


@respx.mock
def test_parsing_numero_objeto_data_link():
    respx.get(URL).mock(return_value=httpx.Response(200, text=HTML))
    itens = list(fonte().listar(datetime(2026, 12, 15).date()))
    assert len(itens) == 2
    a, b = itens
    assert a.fonte == "COPASA" and a.orgao == "COPASA"
    assert a.id_controle == "COPASA-LPCC 05.2026/0123"
    assert "análises laboratoriais" in a.objeto
    assert a.data_encerramento == datetime(2027, 1, 20, 9, 30, tzinfo=BRT)
    assert b.data_encerramento == datetime(2027, 2, 5, 23, 59, 59, tzinfo=BRT)
    assert a.link_origem == "https://www.copasa.com.br/licitacoes/edital?id=123"
    assert b.link_origem == "https://www.copasa.com.br/licitacoes/edital?id=200"
    assert a.municipio_ibge is None and a.municipio_nome is None


@respx.mock
@pytest.mark.parametrize("html", [
    "<html><body><p>Nova página</p></body></html>",
    HTML.replace('class="numero"', 'class="n"'),
    HTML.replace('class="objeto"', 'class="o"'),
])
def test_html_mudou_levanta_FonteIndisponivel(html):
    respx.get(URL).mock(return_value=httpx.Response(200, text=html))
    with pytest.raises(FonteIndisponivel, match="estrutura da página da COPASA mudou"):
        list(fonte().listar(datetime(2026, 12, 15).date()))


@respx.mock
def test_http_erro_levanta_FonteIndisponivel():
    respx.get(URL).mock(return_value=httpx.Response(503))
    with pytest.raises(FonteIndisponivel):
        list(fonte().listar(datetime(2026, 12, 15).date()))


def test_config_padrao_copasa_inativa():
    c = carregar_config("config.yaml")
    assert c.copasa.ativo is False
    assert {"item", "numero", "objeto", "data", "link"} <= set(c.copasa.seletores)


def _montar(monkeypatch, ativo):
    cfg = carregar_config("config.yaml")
    cfg.copasa.ativo = ativo
    monkeypatch.setattr(jobs, "carregar_config", lambda: cfg)
    monkeypatch.setattr(jobs, "carregar_perfil", lambda: None)
    monkeypatch.setattr(jobs, "carregar_municipios", lambda *a, **k: {})
    monkeypatch.setattr(jobs, "SupabaseRepo", lambda *a: None)
    monkeypatch.setattr(jobs, "criar_cliente", lambda: None)
    monkeypatch.setattr(jobs.Emailer, "do_ambiente", classmethod(lambda cls: None))
    monkeypatch.setenv("SUPABASE_URL", "x")
    monkeypatch.setenv("SUPABASE_SERVICE_KEY", "y")
    return jobs.montar_deps()


def test_montar_deps_inclui_copasa_so_quando_ativo(monkeypatch):
    assert [f.nome for f in _montar(monkeypatch, False).fontes] == ["PNCP"]
    assert [f.nome for f in _montar(monkeypatch, True).fontes] == ["PNCP", "COPASA"]


@respx.mock
def test_data_sem_hora_nao_encerra_no_ultimo_dia(cfg, ia):
    respx.get(URL).mock(return_value=httpx.Response(200, text=HTML))
    agora = datetime(2027, 2, 5, 12, 0, tzinfo=BRT)  # dia do prazo, meio-dia
    d = deps(cfg, fontes=[fonte()], repo=FakeRepo())
    jobs.varredura(agora, d)
    o = next(o for o in d.repo.todas() if "ETEs" in o.objeto)
    assert o.status != "Encerrado"
    assert o in d.repo.abertas()


@respx.mock
def test_copasa_sem_cidade_no_objeto_fica_como_regional(cfg, ia):
    respx.get(URL).mock(return_value=httpx.Response(200, text=HTML))
    d = deps(cfg, fontes=[fonte()], repo=FakeRepo())
    jobs.checagem(datetime(2026, 12, 17, 10, 0, tzinfo=BRT), d)
    ops = d.repo.todas()
    assert len(ops) == 2
    assert all(o.regional and o.dist_km is None
               and o.municipio_exibicao == "COPASA – MG" for o in ops)


@respx.mock
def test_cliente_injetado_envia_user_agent_e_timeout():
    rota = respx.get(URL).mock(return_value=httpx.Response(200, text=HTML))
    with httpx.Client() as cli:
        list(FonteCOPASA(CopasaConfig(ativo=True, url=URL), http=cli, pausa=0)
             .listar(datetime(2026, 12, 15).date()))
    req = rota.calls[0].request
    assert req.headers["user-agent"] == "monitor-licitacoes/1.0"
    assert req.extensions["timeout"]["read"] == 30
