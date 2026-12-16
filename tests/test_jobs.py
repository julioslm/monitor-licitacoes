from urllib.parse import quote
from datetime import datetime, timedelta, timezone

import pytest

from monitor import jobs
from monitor.config import PerfilLabPlan
from monitor.jobs import Deps, checagem, resumo, varredura
from monitor.modelos import Arquivo, Contratacao, ItemAderencia, ResumoIA
from monitor.municipios import carregar_municipios
from monitor.pncp import FonteIndisponivel
from monitor.prazos import BRT
from monitor.repo import FakeRepo

MUNICIPIOS = carregar_municipios(250)
# 2026-12-17 é quinta: próxima quarta = 23/12; próximo resumo = 01/01/2027.
QUI = datetime(2026, 12, 17, 10, 0, tzinfo=BRT)
SEX = datetime(2026, 12, 18, 10, 0, tzinfo=BRT)


def ct(n=1, objeto="Análises laboratoriais de água potável", enc=None, **kw):
    base = dict(
        id_controle=f"11222333000181-1-{n:06d}/2026", cnpj="11222333000181",
        ano=2026, sequencial=n, orgao="SAAE Divinópolis", municipio_ibge="3122306",
        municipio_nome="Divinópolis", objeto=objeto,
        data_publicacao=QUI - timedelta(days=1),
        data_encerramento=enc or datetime(2027, 1, 20, 9, 0, tzinfo=BRT),
        situacao="Divulgada no PNCP",
    )
    base.update(kw)
    return Contratacao(**base)


class FonteFake:
    def __init__(self, itens, nome="PNCP", erro=None):
        self.nome, self.itens, self.erro = nome, list(itens), erro

    def listar(self, hoje):
        yield from self.itens
        if self.erro:
            raise self.erro


class PNCPFake:
    """buscar: id em `atual` -> valor dado (None = removida); senão ct(n) inalterada."""

    def __init__(self, atual=None, arquivos=()):
        self.atual = atual or {}
        self.arquivos = list(arquivos)
        self.buscados = []

    def buscar(self, id_controle):
        self.buscados.append(id_controle)
        if id_controle in self.atual:
            return self.atual[id_controle]
        return ct(int(id_controle.split("-")[2].split("/")[0]))

    def listar_arquivos(self, c):
        return self.arquivos


class EmailerFake:
    def __init__(self):
        self.enviados = []

    def enviar(self, assunto, html):
        self.enviados.append((assunto, html))


def resumo_ia(relevancia=8, categorias=("ambiental",)):
    return ResumoIA(
        categorias=list(categorias), relevancia=relevancia, objeto_resumido="x",
        motivo="m", fonte_texto="objeto",
        exigencias=[ItemAderencia(exigencia="coleta", tipo="servico", status="atende")],
    )


@pytest.fixture
def ia(monkeypatch):
    """Relevância por id_controle (padrão 8); None simula falha da IA."""
    notas: dict[str, int | None] = {}
    chamadas: list[str] = []

    def fake(c, texto, cfg, cliente, perfil):
        chamadas.append(c.id_controle)
        nota = notas.get(c.id_controle, 8)
        return None if nota is None else resumo_ia(nota)

    monkeypatch.setattr(jobs, "ler_edital", fake)
    fake.notas, fake.chamadas = notas, chamadas
    return fake


def deps(cfg, itens=(), fontes=None, pncp=None, repo=None):
    return Deps(
        cfg=cfg, perfil=PerfilLabPlan(), municipios=MUNICIPIOS,
        fontes=fontes if fontes is not None else [FonteFake(itens)],
        pncp=pncp or PNCPFake(), repo=repo or FakeRepo(), ia_cliente=object(),
        emailer=EmailerFake(), baixar=lambda url: b"", painel_url="https://painel",
        agora=lambda: QUI,
    )


def get(repo, n):
    return next(o for o in repo.todas() if o.sequencial == n)


def alertas(d):
    return [e for e in d.emailer.enviados if e[0].startswith("URGENTE")]


# --- testes do brief -------------------------------------------------------

def test_mesmo_edital_checagem_e_varredura_um_alerta(cfg, ia):
    c = ct(1, enc=datetime(2026, 12, 22, 17, 0, tzinfo=BRT))
    d = deps(cfg, [c])
    checagem(QUI, d)
    assert len(alertas(d)) == 1 and get(d.repo, 1).relevancia is None
    varredura(SEX, d)
    assert len(d.repo.todas()) == 1
    assert len(alertas(d)) == 1
    assert get(d.repo, 1).relevancia == 8 and get(d.repo, 1).alertado_em is not None


def test_adiado_atualiza_data(cfg, ia):
    repo = FakeRepo()
    d = deps(cfg, [ct(1)], repo=repo)
    checagem(QUI, d)
    nova = datetime(2027, 2, 10, 9, 0, tzinfo=BRT)
    pncp = PNCPFake({ct(1).id_controle: ct(1, enc=nova, situacao="Divulgada no PNCP")})
    d2 = deps(cfg, [], pncp=pncp, repo=repo)
    varredura(SEX, d2)
    o = get(repo, 1)
    assert o.data_encerramento == nova and o.status == "Novo"
    assert o.municipio_exibicao == "Divinópolis"  # localização preservada


def test_revogado_e_vencido_viram_encerrado(cfg, ia):
    repo = FakeRepo()
    d = deps(cfg, [ct(1), ct(2), ct(3), ct(4)], repo=repo)
    checagem(QUI, d)
    ids = {n: ct(n).id_controle for n in (1, 2, 3, 4)}
    pncp = PNCPFake({
        ids[1]: ct(1, situacao="Revogada"),
        ids[2]: ct(2, enc=datetime(2026, 12, 17, 23, 0, tzinfo=BRT)),  # vence antes de SEX
        ids[3]: ct(3, situacao="Suspensa"),
        ids[4]: None,  # 404 (pode ser transitório)
    })
    d2 = deps(cfg, [], pncp=pncp, repo=repo)
    varredura(SEX, d2)
    assert get(repo, 1).status == "Encerrado"
    assert get(repo, 2).status == "Encerrado"
    assert get(repo, 3).status == "Novo" and get(repo, 3).situacao == "Suspensa"
    assert get(repo, 4).status == "Novo"  # 404 não encerra; prazo futuro
    assert any(ids[4] in e for e in repo.execucoes[-1]["erros"])
    assert {o.sequencial for o in repo.abertas()} == {3, 4}


def test_relevancia_baixa_descartado_auto_fora_do_resumo(cfg, ia):
    ia.notas[ct(2).id_controle] = 2
    d = deps(cfg, [ct(1), ct(2)])
    varredura(SEX, d)
    assert get(d.repo, 2).status == "Descartado auto"
    assert get(d.repo, 2).relevancia == 2
    assert get(d.repo, 1).status == "Novo"
    d.emailer.enviados.clear()
    resumo(datetime(2027, 1, 1, 7, 0, tzinfo=BRT), d)
    (assunto, html), = d.emailer.enviados
    assert "(1 oportunidades)" in assunto


def test_fonte_falha_registra_erro_e_continua(cfg, ia):
    falha = FonteFake([ct(1)], nome="COPASA", erro=FonteIndisponivel("fora do ar"))
    ok = FonteFake([ct(2)])
    d = deps(cfg, fontes=[falha, ok])
    codigo = varredura(SEX, d)
    assert codigo == 0
    assert {o.sequencial for o in d.repo.todas()} == {1, 2}  # mantém o que já veio
    ex, = d.repo.execucoes
    assert ex["tipo"] == "varredura" and ex["novos"] == 2
    assert any("COPASA" in e and "fora do ar" in e for e in ex["erros"])


def test_todas_fontes_falham_sai_com_erro(cfg, ia):
    d = deps(cfg, fontes=[FonteFake([], erro=FonteIndisponivel("x"))])
    assert checagem(QUI, d) == 1
    assert d.repo.execucoes[0]["erros"]


def test_resumo_so_novos_desde_ultimo_envio(cfg, ia):
    repo = FakeRepo()
    d = deps(cfg, [ct(1), ct(2)], repo=repo)
    varredura(SEX, d)
    repo.registrar_envio("resumo", 2)
    repo.atualizar(ct(2).id_controle, status="Interesse")
    marco = repo.ultimo_envio("resumo")
    varredura(SEX, deps(cfg, [ct(3)], repo=repo))
    assert get(repo, 3).criado_em > marco
    d3 = deps(cfg, repo=repo)
    resumo(datetime(2027, 1, 1, 7, 0, tzinfo=BRT) - timedelta(days=2), d3)
    (assunto, html), = d3.emailer.enviados
    assert "(2 oportunidades)" in assunto  # ct3 (novo) + ct2 (Interesse); ct1 não
    assert repo.envios[-1]["qtd"] == 2


# --- testes adicionais ------------------------------------------------------

def test_alerta_limite_proxima_quarta_na_checagem(cfg, ia):
    antes = ct(1, enc=datetime(2026, 12, 23, 8, 0, tzinfo=BRT))    # qua 08:00 -> alerta
    depois = ct(2, enc=datetime(2026, 12, 24, 0, 0, tzinfo=BRT))    # qui 00:00 -> não
    vencido = ct(3, enc=datetime(2026, 12, 17, 9, 0, tzinfo=BRT))   # já passou
    sem_prazo = ct(4)
    sem_prazo = sem_prazo.model_copy(update={"data_encerramento": None})
    d = deps(cfg, [antes, depois, vencido, sem_prazo])
    checagem(QUI, d)
    (assunto, html), = alertas(d)
    assert "1 licitação" in assunto
    assert assunto.endswith("antes da próxima varredura (quarta-feira)")
    assert get(d.repo, 1).alertado_em is not None
    assert get(d.repo, 2).alertado_em is None
    assert get(d.repo, 4).alertado_em is None


def test_alerta_varredura_ate_proximo_resumo(cfg, ia):
    antes = ct(1, enc=datetime(2027, 1, 1, 23, 0, tzinfo=BRT))   # dia do resumo -> alerta
    depois = ct(2, enc=datetime(2027, 1, 2, 0, 0, tzinfo=BRT))   # dia seguinte -> não
    baixa = ct(3, enc=datetime(2026, 12, 30, 9, 0, tzinfo=BRT))
    ia.notas[baixa.id_controle] = 1
    d = deps(cfg, [antes, depois, baixa])
    varredura(SEX, d)
    (assunto, html), = alertas(d)
    assert "1 licitação" in assunto and assunto.endswith("antes do próximo resumo")
    assert get(d.repo, 1).alertado_em is not None
    assert get(d.repo, 2).alertado_em is None
    assert get(d.repo, 3).alertado_em is None


def test_sem_urgentes_nao_envia_alerta(cfg, ia):
    d = deps(cfg, [ct(1, enc=datetime(2027, 3, 1, tzinfo=BRT))])
    checagem(QUI, d)
    assert d.emailer.enviados == []


def test_resumo_exclui_descartado_auto_e_encerrado(cfg, ia):
    repo = FakeRepo()
    varredura(SEX, deps(cfg, [ct(1), ct(2), ct(3), ct(4)], repo=repo))
    repo.atualizar(ct(1).id_controle, status="Descartado auto")
    repo.atualizar(ct(2).id_controle, status="Encerrado")
    repo.atualizar(ct(3).id_controle, status="Descartado")
    d = deps(cfg, repo=repo)
    resumo(datetime(2026, 12, 20, 7, 0, tzinfo=BRT), d)
    (assunto, _), = d.emailer.enviados
    assert "(1 oportunidades)" in assunto
    assert repo.envios[-1] == {**repo.envios[-1], "tipo": "resumo", "qtd": 1}


def test_resumo_vazio_envia_mesmo_assim(cfg, ia):
    d = deps(cfg)
    resumo(QUI, d)
    (assunto, _), = d.emailer.enviados
    assert "(0 oportunidades)" in assunto
    assert d.repo.envios[0]["qtd"] == 0


def test_proposta_enviada_nao_muda_quando_vence(cfg, ia):
    repo = FakeRepo()
    checagem(QUI, deps(cfg, [ct(1), ct(2)], repo=repo))
    repo.atualizar(ct(1).id_controle, status="Proposta enviada")
    repo.atualizar(ct(2).id_controle, status="Interesse")
    depois = datetime(2027, 1, 25, 10, 0, tzinfo=BRT)  # após o encerramento (20/01)
    pncp = PNCPFake({ct(1).id_controle: ct(1), ct(2).id_controle: ct(2)})
    varredura(depois, deps(cfg, [], pncp=pncp, repo=repo))
    assert get(repo, 1).status == "Proposta enviada"
    assert get(repo, 2).status == "Encerrado"


def test_checagem_ignora_publicados_ha_mais_de_7_dias_e_fora_da_regiao(cfg, ia):
    velho = ct(1, data_publicacao=QUI - timedelta(days=8))
    sem_data = ct(2, data_publicacao=None)
    fora = ct(3, municipio_ibge="3170206", municipio_nome="Uberlândia", objeto="Análises de água")
    irrelevante = ct(4, objeto="Aquisição de pneus")
    d = deps(cfg, [velho, sem_data, fora, irrelevante])
    checagem(QUI, d)
    assert {o.sequencial for o in d.repo.todas()} == {2}
    assert get(d.repo, 2).categorias == ["agua"] and get(d.repo, 2).relevancia is None
    assert ia.chamadas == []  # checagem não usa IA


def test_ia_falha_mantem_relevancia_nula_e_continua(cfg, ia):
    ia.notas[ct(1).id_controle] = None
    d = deps(cfg, [ct(1), ct(2)])
    assert varredura(SEX, d) == 0
    assert get(d.repo, 1).relevancia is None and get(d.repo, 1).status == "Novo"
    assert get(d.repo, 2).relevancia == 8
    assert get(d.repo, 2).aderencia_faixa == "Alta" and get(d.repo, 2).aderencia_pct == 100
    assert get(d.repo, 2).categorias == ["ambiental"]  # IA sobrepõe palavras-chave
    assert isinstance(get(d.repo, 2).resumo_ia["exigencias"], list)
    # nova checagem não apaga as categorias da IA
    checagem(SEX, deps(cfg, [ct(2)], repo=d.repo))
    assert get(d.repo, 2).categorias == ["ambiental"]


def test_excecao_por_item_registrada_e_segue(cfg, ia, monkeypatch):
    def quebra(arquivos, baixar, max_chars):
        raise RuntimeError("pdf quebrado")

    monkeypatch.setattr(jobs, "extrair_texto", quebra)
    arq = Arquivo(nome="edital.pdf", url="https://x/edital.pdf")
    d = deps(cfg, [ct(1), ct(2)], pncp=PNCPFake(arquivos=[arq]))
    assert varredura(SEX, d) == 1  # nenhuma análise concluída -> job vermelho
    erros = d.repo.execucoes[0]["erros"]
    assert sum("pdf quebrado" in e for e in erros) == 2  # um por item, segue adiante
    assert get(d.repo, 1).relevancia is None


def test_cli_parse(monkeypatch):
    chamado = {}
    class D:
        agora = staticmethod(lambda: QUI)

    monkeypatch.setattr(jobs, "montar_deps", D)
    monkeypatch.setattr(jobs, "checagem", lambda hoje, d: chamado.setdefault("ok", (hoje, d)) and 0)
    assert jobs.main(["checagem"]) == 0
    assert isinstance(chamado["ok"][1], D) and chamado["ok"][0] == QUI
    with pytest.raises(SystemExit):
        jobs.main(["outro"])


def test_alerta_ignora_status_do_dono(cfg, ia):
    repo = FakeRepo()
    enc = datetime(2026, 12, 22, 17, 0, tzinfo=BRT)
    repo.upsert(jobs._oportunidade(ct(1, enc=enc), deps(cfg)).model_copy(
        update={"status": "Proposta enviada"}))
    d = deps(cfg, [ct(1, enc=enc)], repo=repo)
    checagem(QUI, d)
    assert alertas(d) == [] and get(repo, 1).alertado_em is None


def test_reaberto_apos_prorrogacao_volta_a_novo(cfg, ia):
    repo = FakeRepo()
    checagem(QUI, deps(cfg, [ct(1)], repo=repo))
    repo.atualizar(ct(1).id_controle, status="Encerrado")  # fechado automaticamente
    nova = datetime(2027, 2, 10, 9, 0, tzinfo=BRT)
    checagem(SEX, deps(cfg, [ct(1, enc=nova)], repo=repo))
    assert get(repo, 1).status == "Novo" and get(repo, 1).data_encerramento == nova
    assert {o.sequencial for o in repo.abertas()} == {1}


def test_encerrado_sem_prazo_futuro_nao_reabre(cfg, ia):
    repo = FakeRepo()
    checagem(QUI, deps(cfg, [ct(1)], repo=repo))
    repo.atualizar(ct(1).id_controle, status="Encerrado")
    checagem(SEX, deps(cfg, [ct(1, situacao="Revogada")], repo=repo))
    assert get(repo, 1).status == "Encerrado"


def test_prorrogacao_de_alertado_reseta_alertado_em(cfg, ia):
    repo = FakeRepo()
    enc = datetime(2026, 12, 22, 17, 0, tzinfo=BRT)
    checagem(QUI, deps(cfg, [ct(1, enc=enc)], repo=repo))
    assert get(repo, 1).alertado_em is not None
    checagem(SEX, deps(cfg, [ct(1, enc=enc)], repo=repo))  # mesma data: mantém
    assert get(repo, 1).alertado_em is not None
    nova = datetime(2027, 2, 10, 9, 0, tzinfo=BRT)
    checagem(SEX, deps(cfg, [ct(1, enc=nova)], repo=repo))
    assert get(repo, 1).alertado_em is None


def test_listagem_com_situacao_revogada_encerra(cfg, ia):
    repo = FakeRepo()
    checagem(QUI, deps(cfg, [ct(1), ct(2)], repo=repo))
    repo.atualizar(ct(2).id_controle, status="Proposta enviada")
    d = deps(cfg, [ct(1, situacao="Revogada"), ct(2, situacao="Anulada")], repo=repo)
    checagem(SEX, d)
    assert get(repo, 1).status == "Encerrado"
    assert get(repo, 2).status == "Proposta enviada"  # status do dono intocado


class RepoSoAbertas(FakeRepo):
    def todas(self):
        raise AssertionError("_alertar deve ler só repo.abertas()")


def test_alertar_le_apenas_abertas(cfg, ia):
    repo = RepoSoAbertas()
    o = jobs._oportunidade(ct(1, enc=datetime(2026, 12, 22, 17, 0, tzinfo=BRT)), deps(cfg))
    repo.upsert(o)
    d = deps(cfg, repo=repo)
    ex = jobs._Execucao("checagem")
    jobs._alertar(d, ex, QUI, datetime(2026, 12, 23).date())
    assert len(alertas(d)) == 1


def test_erros_parciais_da_fonte_vao_para_execucao(cfg, ia):
    fonte = FonteFake([ct(1)])
    fonte.erros = ["modalidade 6: HTTP 500"]
    d = deps(cfg, fontes=[fonte])
    assert checagem(QUI, d) == 0
    assert any("PNCP" in e and "modalidade 6: HTTP 500" in e
               for e in d.repo.execucoes[0]["erros"])


def test_fonte_pncp_expoe_erros_do_cliente():
    class P:
        erros = ["modalidade 8: x"]
    assert jobs.FontePNCP(P(), "MG").erros == ["modalidade 8: x"]


def test_ia_nenhuma_analise_concluida_sai_com_erro(cfg, ia):
    ia.notas[ct(1).id_controle] = None
    ia.notas[ct(2).id_controle] = None
    d = deps(cfg, [ct(1), ct(2)])
    assert varredura(SEX, d) == 1
    assert "IA indisponível: nenhuma análise concluída" in d.repo.execucoes[0]["erros"]


def test_ia_sem_candidatos_nao_e_erro(cfg, ia):
    d = deps(cfg, [])
    assert varredura(SEX, d) == 0
    assert not any("IA indisponível" in e for e in d.repo.execucoes[0]["erros"])


class PushFake:
    def __init__(self, erro=None):
        self.enviados, self.erro = [], erro

    def enviar(self, titulo, corpo, url=""):
        if self.erro:
            raise self.erro
        self.enviados.append((titulo, corpo, url))
        return 1, []


def test_push_avisa_editais_novos_menos_os_descartados_pela_ia(cfg, ia):
    ia.notas[ct(2).id_controle] = 1  # irrelevante -> Descartado auto
    d = deps(cfg, [ct(1), ct(2)])
    d.push = PushFake()
    assert varredura(SEX, d) == 0
    novos = [e for e in d.push.enviados if "novo" in e[0]]
    assert len(novos) == 1 and novos[0][0].startswith("1 edital")
    assert "Divinópolis" in novos[0][1]
    # um edital só: o toque abre direto a licitação no painel
    assert novos[0][2] == "https://painel#op=" + quote(ct(1).id_controle, safe="")
    # segunda execução: nada novo, nenhum aviso de novos
    d.push.enviados.clear()
    varredura(SEX, d)
    assert not [e for e in d.push.enviados if "novo" in e[0]]


def test_push_acompanha_alerta_urgente_e_falha_nao_derruba_job(cfg, ia):
    urgente = ct(1, enc=QUI + timedelta(days=2))
    d = deps(cfg, [urgente])
    d.push = PushFake()
    assert checagem(QUI, d) == 0
    titulos = [e[0] for e in d.push.enviados]
    assert any(t.startswith("URGENTE") for t in titulos) and alertas(d)
    d2 = deps(cfg, [ct(5)])
    d2.push = PushFake(erro=RuntimeError("fora do ar"))
    assert checagem(QUI, d2) == 0
    assert any("push indisponível" in e for e in d2.repo.execucoes[-1]["erros"])


def test_teste_alerta(cfg):
    d = deps(cfg)
    assert jobs.teste_alerta(QUI, d) == 1  # sem push configurado
    d.push = PushFake()
    assert jobs.teste_alerta(QUI, d) == 0 and d.push.enviados[0][0].startswith("Teste")


def test_link_varios_editais_abre_o_painel(cfg):
    d = deps(cfg)
    assert jobs._link(d, [ct(1), ct(2)]) == "https://painel"
    assert jobs._link(d, [ct(1)]).startswith("https://painel#op=")


def test_falha_no_job_avisa_por_push(cfg, ia):
    ia.notas[ct(1).id_controle] = None
    d = deps(cfg, [ct(1)])
    d.push = PushFake()
    assert varredura(SEX, d) == 1
    falhas = [e for e in d.push.enviados if "falha" in e[0]]
    assert falhas and "IA sem resposta" in falhas[0][1]


def test_job_sem_falha_nao_avisa_falha(cfg, ia):
    d = deps(cfg, [ct(1)])
    d.push = PushFake()
    assert varredura(SEX, d) == 0
    assert not [e for e in d.push.enviados if "falha" in e[0]]


def test_aviso_falha_leva_ao_registro_do_github(cfg, monkeypatch):
    monkeypatch.setenv("GITHUB_WORKFLOW", "Checagem diária")
    monkeypatch.setenv("GITHUB_RUN_URL", "https://github.com/x/y/actions/runs/1")
    d = deps(cfg)
    d.push = PushFake()
    assert jobs.aviso_falha(QUI, d) == 0
    titulo, _, url = d.push.enviados[0]
    assert "Checagem diária" in titulo and url.endswith("/runs/1")


def test_whatsapp_recebe_os_mesmos_avisos_do_app(cfg, ia):
    d = deps(cfg, [ct(1)])
    d.push, d.whatsapp = PushFake(), PushFake()
    assert varredura(SEX, d) == 0
    assert d.whatsapp.enviados and d.whatsapp.enviados == d.push.enviados


def test_so_whatsapp_sem_app_tambem_funciona(cfg):
    d = deps(cfg)
    d.whatsapp = PushFake()
    assert jobs.teste_alerta(QUI, d) == 0 and d.whatsapp.enviados


def test_aviso_falha_nao_repete_se_o_job_ja_avisou(cfg, ia, monkeypatch, tmp_path):
    marca = tmp_path / "avisada"
    monkeypatch.setenv("MONITOR_FALHA_AVISADA", str(marca))
    ia.notas[ct(1).id_controle] = None
    d = deps(cfg, [ct(1)])
    d.push = PushFake()
    assert varredura(SEX, d) == 1 and marca.exists()
    d.push.enviados.clear()
    assert jobs.aviso_falha(QUI, d) == 0 and d.push.enviados == []


def test_mascara_apikeys_do_whatsapp_no_github(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("WHATSAPP_DESTINOS", "5537999990000:111, 5537988880000:222")
    jobs._mascarar_segredos()
    assert capsys.readouterr().out.split() == ["::add-mask::111", "::add-mask::222"]


def test_raio_vigente_usa_o_do_painel_e_cai_no_padrao():
    from monitor.repo import FakeRepo
    r = FakeRepo()
    assert jobs.raio_vigente(r, 250) == 250  # painel sem valor
    r.raio = 180
    assert jobs.raio_vigente(r, 250) == 180
    r.raio = 5000  # fora dos limites: ignora
    assert jobs.raio_vigente(r, 250) == 250

    class Quebrado:
        def ler_raio(self):
            raise RuntimeError("tabela configuracao não existe")
    assert jobs.raio_vigente(Quebrado(), 250) == 250
