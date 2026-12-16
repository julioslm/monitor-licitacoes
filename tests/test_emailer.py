from datetime import date, datetime

import httpx
import pytest
import respx

from monitor.emailer import Emailer, ErroEnvio, render_alerta, render_resumo
from monitor.prazos import BRT

PAINEL = "https://painel.example.com"


def op(**kw):
    base = dict(
        id_controle="1", cnpj="1", ano=2026, sequencial=1,
        orgao="Prefeitura X", municipio_exibicao="Itaúna", dist_km=62.4,
        categorias=["agua"], objeto="Monitoramento de água",
        valor_estimado=180000.0,
        data_encerramento=datetime(2026, 12, 20, 14, 30, tzinfo=BRT),
        link_origem="https://pncp.gov.br/app/editais/1/2026/1",
        aderencia_pct=85, aderencia_faixa="Alta",
    )
    base.update(kw)
    from monitor.modelos import Oportunidade
    return Oportunidade(**base)


def test_resumo_assunto_e_campos():
    assunto, html = render_resumo([op()], PAINEL, date(2026, 12, 15))
    assert assunto == "Licitações ambientais – resumo de 15/12/2026 (1 oportunidades)"
    for txt in ["Prefeitura X", "Itaúna", "62 km", "Monitoramento de água",
                "R$ 180.000,00", "Propostas até 20/12 14:30",
                "https://pncp.gov.br/app/editais/1/2026/1", PAINEL,
                "Aderência LabPlan: Alta 85%"]:
        assert txt in html


def test_ordem_categorias_primeira_categoria_e_outros():
    ops = [
        op(id_controle="a", objeto="OBJ-AMB", categorias=["ambiental"]),
        op(id_controle="b", objeto="OBJ-LIC", categorias=["licenciamento"]),
        op(id_controle="c", objeto="OBJ-MULTI", categorias=["agua", "ambiental"]),
        op(id_controle="d", objeto="OBJ-NADA", categorias=[]),
    ]
    _, html = render_resumo(ops, PAINEL, date(2026, 12, 15))
    pos = [html.index(x) for x in ["OBJ-MULTI", "OBJ-LIC", "OBJ-AMB", "OBJ-NADA"]]
    assert pos == sorted(pos)
    assert html.count("OBJ-MULTI") == 1
    assert "Outros" in html


def test_regional_sem_valor_sem_prazo_sem_dados():
    o = op(regional=True, dist_km=None, valor_estimado=None,
           data_encerramento=None, aderencia_faixa=None, aderencia_pct=None)
    _, html = render_resumo([o], PAINEL, date(2026, 12, 15))
    assert "regional" in html
    assert "não informado" in html
    assert "prazo não informado" in html
    assert "Aderência LabPlan: Sem dados" in html
    o2 = op(aderencia_faixa="Sem dados", aderencia_pct=0)
    assert "Aderência LabPlan: Sem dados" in render_resumo([o2], PAINEL, date(2026, 12, 15))[1]


def test_lista_vazia():
    assunto, html = render_resumo([], PAINEL, date(2026, 12, 15))
    assert "Nenhuma oportunidade nova nesta quinzena" in html
    assert "(0 oportunidades)" in assunto


def test_autoescape():
    _, html = render_resumo([op(objeto="<script>x</script>")], PAINEL, date(2026, 12, 15))
    assert "<script>x</script>" not in html
    assert "&lt;script&gt;" in html


def test_alerta():
    assunto, html = render_alerta([op(), op(id_controle="2")], PAINEL)
    assert assunto == "URGENTE: 2 licitação(ões) encerram antes do próximo resumo"
    assert "Propostas até 20/12 14:30" in html and PAINEL in html


def test_alerta_motivo_personalizado():
    assunto, _ = render_alerta([op()], PAINEL, motivo="antes da próxima varredura (quarta-feira)")
    assert assunto == "URGENTE: 1 licitação(ões) encerram antes da próxima varredura (quarta-feira)"


@respx.mock
def test_enviar_ok():
    rota = respx.post("https://api.resend.com/emails").mock(
        return_value=httpx.Response(200, json={"id": "x"}))
    Emailer("k", "a@b.com").enviar("Assunto", "<p>oi</p>")
    req = rota.calls[0].request
    assert req.headers["authorization"] == "Bearer k"
    import json
    corpo = json.loads(req.content)
    assert corpo == {"from": "Monitor de Licitações <onboarding@resend.dev>",
                     "to": ["a@b.com"], "subject": "Assunto", "html": "<p>oi</p>"}


@respx.mock
def test_enviar_erro():
    respx.post("https://api.resend.com/emails").mock(
        return_value=httpx.Response(422, json={"message": "bad"}))
    with pytest.raises(ErroEnvio):
        Emailer("k", "a@b.com").enviar("A", "h")


def test_do_ambiente(monkeypatch):
    monkeypatch.setenv("RESEND_API_KEY", "kk")
    monkeypatch.setenv("EMAIL_DESTINO", "d@x.com")
    monkeypatch.setenv("EMAIL_REMETENTE", "R <r@x.com>")
    e = Emailer.do_ambiente()
    assert (e.api_key, e.destino, e.remetente) == ("kk", "d@x.com", "R <r@x.com>")
    monkeypatch.delenv("EMAIL_REMETENTE")
    assert "onboarding@resend.dev" in Emailer.do_ambiente().remetente


def test_alerta_html_usa_motivo():
    _, html = render_alerta([op()], PAINEL, motivo="antes da próxima varredura (quarta-feira)")
    assert "antes da próxima varredura (quarta-feira)" in html
    assert "próximo resumo" not in html


def test_varios_destinos_separados_por_virgula_ou_ponto_e_virgula():
    e = Emailer("k", " a@b.com, c@d.com ;e@f.com,, ")
    assert e.destinos == ["a@b.com", "c@d.com", "e@f.com"]
