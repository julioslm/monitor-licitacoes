import json
from types import SimpleNamespace

from monitor.config import PerfilLabPlan, carregar_config
from monitor.ia import ler_edital, montar_prompt
from monitor.modelos import Contratacao, TextoEdital

CFG = carregar_config("config.yaml")
PERFIL = PerfilLabPlan(servicos=["água"], acreditacoes=[])
C = Contratacao(id_controle="1", cnpj="1", ano=2026, sequencial=1, orgao="SAAE Teste",
                municipio_nome="Divinópolis", modalidade="Pregão", objeto="Monitoramento de efluentes",
                valor_estimado=1000.0)

RESP = {
    "categorias": ["ambiental"], "relevancia": 9, "objeto_resumido": "Monitoramento",
    "valor_estimado": 1000.0, "data_encerramento": None, "vigencia": "12 meses",
    "servicos": ["coleta"], "habilitacao_tecnica": [], "documentos": [], "plataforma": None,
    "motivo": "monitoramento", "fonte_texto": "ocr",
    "exigencias": [{"exigencia": "ISO 17025", "tipo": "acreditacao", "status": "verificar", "nota": "n/i"}],
}


class FakeCliente:
    def __init__(self, respostas):
        self.respostas = list(respostas)
        self.chamadas = []
        self.messages = self

    def create(self, **kw):
        self.chamadas.append(kw)
        r = self.respostas.pop(0)
        if isinstance(r, Exception):
            raise r
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=r)])


def test_resposta_valida_vira_ResumoIA():
    cli = FakeCliente(["```json\n" + json.dumps(RESP) + "\n```"])
    r = ler_edital(C, TextoEdital(texto="edital", fonte="pdf"), CFG, cli, PERFIL)
    assert r.relevancia == 9 and r.exigencias[0].status == "verificar"
    assert r.fonte_texto == "pdf"  # definido pelo código, não pelo modelo
    assert cli.chamadas[0]["model"] == CFG.ia_modelo


def test_json_invalido_tenta_de_novo_e_retorna_None():
    cli = FakeCliente(["lixo", "mais lixo"])
    assert ler_edital(C, TextoEdital(texto="x", fonte="pdf"), CFG, cli, PERFIL) is None
    assert len(cli.chamadas) == 2


def test_json_invalido_depois_valido():
    cli = FakeCliente(["lixo", json.dumps(RESP)])
    assert ler_edital(C, TextoEdital(texto="x", fonte="pdf"), CFG, cli, PERFIL) is not None
    assert len(cli.chamadas) == 2


def test_excecao_da_api_conta_como_falha_e_nao_levanta():
    cli = FakeCliente([RuntimeError("boom"), RuntimeError("boom")])
    assert ler_edital(C, TextoEdital(texto="x", fonte="pdf"), CFG, cli, PERFIL) is None
    assert len(cli.chamadas) == 2


def test_validacao_falha_tambem_retenta():
    ruim = dict(RESP, relevancia=99)
    cli = FakeCliente([json.dumps(ruim), json.dumps(RESP)])
    assert ler_edital(C, TextoEdital(texto="x", fonte="pdf"), CFG, cli, PERFIL).relevancia == 9
    assert len(cli.chamadas) == 2


def test_prompt_contem_perfil_e_texto():
    p = montar_prompt(C, TextoEdital(texto="TEXTO DO EDITAL AQUI", fonte="pdf"), CFG, PERFIL)
    assert CFG.perfil_laboratorio.strip()[:40] in p
    assert "TEXTO DO EDITAL AQUI" in p
    assert "SAAE Teste" in p and "Divinópolis" in p and "Pregão" in p and "Monitoramento de efluentes" in p


def test_prompt_contem_perfil_labplan():
    p = montar_prompt(C, TextoEdital(texto="t", fonte="pdf"), CFG, PERFIL)
    assert "água" in p
    assert "a informar" in p  # listas vazias
    assert "marque 'verificar' quando o perfil não informa" in p
    assert "não reduzem" in p


def test_fonte_objeto_quando_sem_texto():
    cli = FakeCliente([json.dumps(RESP)])
    t = TextoEdital(texto="Monitoramento de efluentes", fonte="objeto")
    r = ler_edital(C, t, CFG, cli, PERFIL)
    assert r.fonte_texto == "objeto"
    assert "apenas o objeto" in cli.chamadas[0]["messages"][0]["content"]


def test_texto_truncado_em_ia_max_chars():
    cfg = CFG.model_copy(update={"ia_max_chars": 10})
    p = montar_prompt(C, TextoEdital(texto="A" * 100, fonte="pdf"), cfg, PERFIL)
    assert "A" * 10 in p and "A" * 11 not in p


def test_pede_saida_estruturada_e_o_esquema_aceita_a_resposta():
    from monitor.ia import ESQUEMA
    cli = FakeCliente([json.dumps(RESP)])
    ler_edital(C, TextoEdital(texto="edital", fonte="pdf"), CFG, cli, PERFIL)
    fmt = cli.chamadas[0]["output_config"]["format"]
    assert fmt["type"] == "json_schema" and fmt["schema"] is ESQUEMA
    campos = {k for k in RESP if k != "fonte_texto"}  # fonte_texto vem do código
    assert set(ESQUEMA["required"]) == campos == set(ESQUEMA["properties"])


def test_resposta_cortada_por_max_tokens_tenta_de_novo():
    class Cortado(FakeCliente):
        def create(self, **kw):
            r = super().create(**kw)
            r.stop_reason = "max_tokens" if len(self.chamadas) == 1 else "end_turn"
            return r
    cli = Cortado([json.dumps(RESP), json.dumps(RESP)])
    r = ler_edital(C, TextoEdital(texto="edital", fonte="pdf"), CFG, cli, PERFIL)
    assert r is not None and len(cli.chamadas) == 2
