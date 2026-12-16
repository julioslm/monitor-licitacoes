"""Jobs do coletor: checagem (diária, sem IA), varredura (quarta, com IA) e resumo.

CLI: python -m monitor.jobs {checagem|varredura|resumo}
Cada job devolve o código de saída (0 = ok; 1 = todas as fontes falharam, o
e-mail não foi enviado ou a IA não concluiu nenhuma análise), para o GitHub Actions ficar vermelho nesses casos.
"""
import argparse
import logging
import os
import sys
from urllib.parse import quote
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Protocol

import httpx

from monitor.aderencia import calcular_aderencia
from monitor.config import Config, PerfilLabPlan, carregar_config, carregar_perfil
from monitor.copasa import FonteCOPASA
from monitor.edital import extrair_texto
from monitor.emailer import Emailer, render_alerta, render_resumo
from monitor.ia import criar_cliente, ler_edital
from monitor.modelos import Contratacao, Oportunidade, TextoEdital
from monitor.municipios import Municipio, carregar_municipios
from monitor.pncp import PNCP, USER_AGENT
from monitor.push import Notificador
from monitor.whatsapp import WhatsApp
from monitor.prazos import BRT, proxima_quarta, proximo_resumo
from monitor.regiao import Localizacao, na_regiao
from monitor.repo import SupabaseRepo
from monitor.triagem import classificar

log = logging.getLogger("monitor.jobs")

JANELA_CHECAGEM = timedelta(days=7)   # checagem: só publicados nos últimos 7 dias
HORIZONTE_DIAS = 365                  # dataFinal da consulta de propostas abertas
RELEVANCIA_MIN = 4
STATUS_AUTO = {"Novo", "Interesse"}   # únicos que o coletor muda sozinho
STATUS_FORA_DO_RESUMO = {"Descartado", "Descartado auto", "Encerrado"}
SITUACAO_ENCERRA = ("revogad", "anulad", "cancelad")


class Fonte(Protocol):
    nome: str

    def listar(self, hoje: date) -> Iterable[Contratacao]: ...


@dataclass
class FontePNCP:
    pncp: PNCP
    uf: str
    nome: str = "PNCP"

    def listar(self, hoje: date) -> Iterable[Contratacao]:
        return self.pncp.listar_abertas(self.uf, hoje + timedelta(days=HORIZONTE_DIAS))

    @property
    def erros(self) -> list[str]:
        """Falhas parciais (por modalidade) da última listagem."""
        return list(getattr(self.pncp, "erros", []) or [])


@dataclass
class Deps:
    cfg: Config
    perfil: PerfilLabPlan
    municipios: dict[str, Municipio]
    fontes: list[Fonte]
    pncp: Any            # buscar(id) / listar_arquivos(c)
    repo: Any            # monitor.repo.Repo
    ia_cliente: Any
    emailer: Any         # enviar(assunto, html)
    baixar: Callable[[str], bytes]
    painel_url: str
    push: Any = None     # Notificador (Web Push) ou None se desativado
    whatsapp: Any = None  # WhatsApp (CallMeBot) ou None se desativado
    agora: Callable[[], datetime] = lambda: datetime.now(timezone.utc)


@dataclass
class _Execucao:
    tipo: str
    inicio: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    encontrados: int = 0
    novos: int = 0
    novos_ids: list[str] = field(default_factory=list)
    erros: list[str] = field(default_factory=list)
    fontes_ok: int = 0
    falha_email: bool = False
    falha_ia: bool = False

    def erro(self, msg: str) -> None:
        log.warning(msg)
        self.erros.append(msg)


def _inicio_do_dia(d: date) -> datetime:
    return datetime.combine(d, time(0, 0), tzinfo=BRT)


def _hoje(agora: datetime) -> date:
    return agora.astimezone(BRT).date()


# --- coleta ------------------------------------------------------------------

def _oportunidade(c: Contratacao, deps: Deps) -> Oportunidade | None:
    loc = na_regiao(c, "", deps.municipios)
    if loc is None and c.fonte == "COPASA":
        # COPASA não informa município: contrato regional/estadual não some
        loc = Localizacao(municipio_nome="COPASA – MG", dist_km=None, regional=True)
    if loc is None:
        return None
    cats = classificar(c.objeto or "", deps.cfg)
    if not cats:
        return None
    return Oportunidade(
        **c.model_dump(), municipio_exibicao=loc.municipio_nome, dist_km=loc.dist_km,
        regional=loc.regional, categorias=sorted(cats))


def _coletar(deps: Deps, ex: _Execucao, agora: datetime,
             desde: datetime | None) -> set[str]:
    """Percorre as fontes, filtra e grava. Devolve os ids vistos nesta execução."""
    existentes = {o.id_controle: o for o in deps.repo.todas()}
    vistos: set[str] = set()
    for fonte in deps.fontes:
        try:
            for c in fonte.listar(_hoje(agora)):
                if desde and c.data_publicacao and c.data_publicacao < desde:
                    continue
                try:
                    o = _oportunidade(c, deps)
                    if o is None:
                        continue
                    atual = existentes.get(o.id_controle)
                    if atual is not None and atual.resumo_ia:
                        # categorias da IA prevalecem sobre as de palavras-chave
                        o = o.model_copy(update={"categorias": []})
                    ex.encontrados += 1
                    vistos.add(o.id_controle)
                    if deps.repo.upsert(o):
                        ex.novos += 1
                        ex.novos_ids.append(o.id_controle)
                    _transicoes(deps, atual, c, agora)
                except Exception as e:  # noqa: BLE001
                    ex.erro(f"{fonte.nome} {c.id_controle}: {e}")
            ex.fontes_ok += 1
        except Exception as e:  # noqa: BLE001 - fonte fora do ar não derruba o job
            ex.erro(f"fonte {fonte.nome} indisponível: {e}")
        for msg in getattr(fonte, "erros", None) or []:
            ex.erro(f"{fonte.nome}: {msg}")  # falhas parciais (ex.: uma modalidade)
    return vistos


# --- atualização dos registros abertos ----------------------------------------

def _encerra(situacao: str | None) -> bool:
    s = (situacao or "").lower()
    return any(t in s for t in SITUACAO_ENCERRA)


def _transicoes(deps: Deps, antes: Oportunidade | None, c: Contratacao,
                agora: datetime) -> None:
    """Mudanças automáticas após gravar dados novos da fonte para `c`.

    - situação revogada/anulada/cancelada -> Encerrado (só Novo/Interesse);
    - Encerrado (sempre automático) com prazo novo no futuro -> volta a Novo;
    - prazo alterado -> zera alertado_em para o novo prazo poder alertar uma vez.
    """
    if antes is None:
        status = "Novo"
        campos: dict[str, Any] = {}
    else:
        status = antes.status
        campos = {}
        if (c.data_encerramento is not None
                and c.data_encerramento != antes.data_encerramento
                and antes.alertado_em is not None):
            campos["alertado_em"] = None
    if _encerra(c.situacao):
        if status in STATUS_AUTO:
            campos["status"] = "Encerrado"
    elif (status == "Encerrado" and c.data_encerramento is not None
          and c.data_encerramento > agora):
        campos["status"] = "Novo"
    if campos:
        deps.repo.atualizar(c.id_controle, **campos)


def _reconsultar(deps: Deps, ex: _Execucao, ja_vistos: set[str],
                 agora: datetime) -> None:
    for o in deps.repo.abertas():
        if o.fonte != "PNCP" or o.id_controle in ja_vistos:
            continue
        try:
            atual = deps.pncp.buscar(o.id_controle)
        except Exception as e:  # noqa: BLE001
            ex.erro(f"re-consulta {o.id_controle}: {e}")
            continue
        if atual is None:
            # 404 pode ser transitório: não encerra; o prazo vencido encerra depois
            ex.erro(f"re-consulta {o.id_controle}: não encontrada na fonte")
            continue
        # dados da fonte atualizados; localização/análise do registro preservadas
        deps.repo.upsert(o.model_copy(update=atual.model_dump()))
        _transicoes(deps, o, atual, agora)


def _encerrar_vencidos(deps: Deps, agora: datetime) -> None:
    for o in deps.repo.abertas():
        if (o.status in STATUS_AUTO and o.data_encerramento is not None
                and o.data_encerramento < agora):
            deps.repo.atualizar(o.id_controle, status="Encerrado")


# --- IA ------------------------------------------------------------------------

def _analisar(deps: Deps, ex: _Execucao) -> None:
    candidatos = concluidas = 0
    for o in deps.repo.abertas():
        if o.relevancia is not None:
            continue
        candidatos += 1
        try:
            arquivos = deps.pncp.listar_arquivos(o) if o.fonte == "PNCP" else []
            texto = (extrair_texto(arquivos, deps.baixar, deps.cfg.ia_max_chars)
                     if arquivos else TextoEdital(texto="", fonte="objeto"))
            r = ler_edital(o, texto, deps.cfg, deps.ia_cliente, deps.perfil)
        except Exception as e:  # noqa: BLE001
            ex.erro(f"IA {o.id_controle}: {e}")
            continue
        if r is None:
            ex.erro(f"IA {o.id_controle}: sem resposta válida (tenta na próxima varredura)")
            continue
        ader = calcular_aderencia(r.exigencias)
        campos: dict[str, Any] = dict(
            resumo_ia=r.model_dump(mode="json"), relevancia=r.relevancia,
            aderencia_pct=ader.percentual, aderencia_faixa=ader.faixa)
        if r.categorias:
            campos["categorias"] = list(r.categorias)
        if r.relevancia < RELEVANCIA_MIN and o.status == "Novo":
            campos["status"] = "Descartado auto"
        deps.repo.atualizar(o.id_controle, **campos)
        concluidas += 1
    if candidatos and not concluidas:
        ex.erro("IA indisponível: nenhuma análise concluída")
        ex.falha_ia = True


# --- e-mails ---------------------------------------------------------------------

def _enviar(deps: Deps, ex: _Execucao, assunto: str, html: str) -> bool:
    try:
        deps.emailer.enviar(assunto, html)
        return True
    except Exception as e:  # noqa: BLE001
        ex.erro(f"falha ao enviar e-mail '{assunto}': {e}")
        ex.falha_email = True
        return False


MOTIVO_CHECAGEM = "antes da próxima varredura (quarta-feira)"


def _alertar(deps: Deps, ex: _Execucao, agora: datetime, limite: date,
             motivo: str = "antes do próximo resumo") -> None:
    # inclusivo: fecha até o fim do dia-limite (BRT) -> alerta antes dele
    corte = _inicio_do_dia(limite + timedelta(days=1))
    urgentes = sorted(
        (o for o in deps.repo.abertas()  # STATUS_AUTO ⊂ abertos
         if o.alertado_em is None and o.status in STATUS_AUTO
         and (o.relevancia is None or o.relevancia >= RELEVANCIA_MIN)
         and o.data_encerramento is not None and agora <= o.data_encerramento < corte),
        key=lambda o: o.data_encerramento)
    if not urgentes:
        return
    _notificar(deps, ex, f"URGENTE: {len(urgentes)} licitação(ões) com prazo curto",
               _lista_curta(urgentes, com_prazo=True), _link(deps, urgentes))
    assunto, html = render_alerta(urgentes, deps.painel_url, motivo)
    if _enviar(deps, ex, assunto, html):
        deps.repo.marcar_alertado([o.id_controle for o in urgentes])


# --- notificações no computador (Web Push) ----------------------------------------

def _lista_curta(ops: list[Oportunidade], com_prazo: bool = False, maximo: int = 3) -> str:
    partes = []
    for o in ops[:maximo]:
        txt = f"{o.municipio_exibicao or o.municipio_nome or '?'}: {(o.objeto or '').strip()[:70]}"
        if com_prazo and o.data_encerramento:
            txt += f" (até {o.data_encerramento.astimezone(BRT):%d/%m})"
        partes.append(txt)
    if len(ops) > maximo:
        partes.append(f"e mais {len(ops) - maximo}")
    return "\n".join(partes)


def _link(deps: Deps, ops: list[Oportunidade]) -> str:
    """Uma licitação: link direto para ela no painel; várias: o painel."""
    if len(ops) == 1 and deps.painel_url:
        return f"{deps.painel_url.split('#')[0]}#op={quote(ops[0].id_controle, safe='')}"
    return deps.painel_url


def _canais(deps: Deps) -> list[tuple[str, Any]]:
    return [(nome, c) for nome, c in (("push", deps.push), ("whatsapp", deps.whatsapp)) if c]


def _notificar(deps: Deps, ex: _Execucao, titulo: str, corpo: str,
               url: str | None = None) -> int:
    """Manda o aviso por todos os canais ativos (app e WhatsApp). Devolve quantos receberam."""
    total = 0
    for nome, canal in _canais(deps):
        try:
            entregues, erros = canal.enviar(titulo, corpo, url or deps.painel_url)
        except Exception as e:  # noqa: BLE001 - notificação nunca derruba o job
            erros, entregues = [f"{nome} indisponível: {type(e).__name__}: {e}"[:300]], 0
        for msg in erros:
            ex.erro(msg)
        total += entregues
        log.info("%s '%s': %d destino(s)", nome, titulo, entregues)
    return total


def _avisar_novos(deps: Deps, ex: _Execucao) -> None:
    """Avisa os editais que entraram nesta execução e não foram descartados pela IA."""
    if not ex.novos_ids:
        return
    ids = set(ex.novos_ids)
    novos = sorted(
        (o for o in deps.repo.abertas()
         if o.id_controle in ids and o.status in STATUS_AUTO
         and (o.relevancia is None or o.relevancia >= RELEVANCIA_MIN)),
        key=lambda o: -(o.relevancia or 0))
    if novos:
        _notificar(deps, ex, f"{len(novos)} edital(is) novo(s) no monitor", _lista_curta(novos),
                   _link(deps, novos))


# --- jobs ------------------------------------------------------------------------

def _finalizar(deps: Deps, ex: _Execucao, exige_fonte: bool = True) -> int:
    deps.repo.registrar_execucao(ex.tipo, ex.inicio, datetime.now(timezone.utc),
                                 ex.encontrados, ex.novos, ex.erros)
    log.info("%s: encontrados=%d novos=%d erros=%d", ex.tipo, ex.encontrados,
             ex.novos, len(ex.erros))
    falhou_fontes = exige_fonte and bool(deps.fontes) and ex.fontes_ok == 0
    codigo = 1 if (falhou_fontes or ex.falha_email or ex.falha_ia) else 0
    if codigo and ex.tipo != "teste_alerta":
        motivos = [m for m, sim in (("fontes fora do ar", falhou_fontes),
                                    ("e-mail não enviado", ex.falha_email),
                                    ("IA sem resposta", ex.falha_ia)) if sim]
        _notificar(deps, ex, f"⚠️ Monitor: falha na {ex.tipo}",
                   "Problema: " + ", ".join(motivos) + ". Verifique o GitHub Actions.",
                   os.environ.get("GITHUB_RUN_URL") or None)
        _marcar_falha_avisada()
    return codigo


def checagem(hoje: datetime, deps: Deps) -> int:
    """Rápida, sem IA: publicados nos últimos 7 dias; alerta o que fecha antes da quarta."""
    ex = _Execucao("checagem")
    _coletar(deps, ex, hoje, desde=hoje - JANELA_CHECAGEM)
    _encerrar_vencidos(deps, hoje)
    _avisar_novos(deps, ex)
    _alertar(deps, ex, hoje, proxima_quarta(_hoje(hoje)), MOTIVO_CHECAGEM)
    return _finalizar(deps, ex)


def varredura(hoje: datetime, deps: Deps) -> int:
    """Completa: coleta, re-consulta abertos, encerra vencidos, IA e alerta."""
    ex = _Execucao("varredura")
    vistos = _coletar(deps, ex, hoje, desde=None)
    _reconsultar(deps, ex, vistos, hoje)
    _encerrar_vencidos(deps, hoje)
    _analisar(deps, ex)
    _avisar_novos(deps, ex)
    _alertar(deps, ex, hoje, proximo_resumo(_hoje(hoje)))
    return _finalizar(deps, ex)


def resumo(hoje: datetime, deps: Deps) -> int:
    """Novos desde o último resumo + marcados com Interesse, abertos e relevantes."""
    ex = _Execucao("resumo")
    ultimo = deps.repo.ultimo_envio("resumo")
    ops: dict[str, Oportunidade] = {}
    for o in deps.repo.todas():
        novo = ultimo is None or (o.criado_em is not None and o.criado_em > ultimo)
        if not (novo or o.status == "Interesse"):
            continue
        if o.status in STATUS_FORA_DO_RESUMO:
            continue
        if o.relevancia is not None and o.relevancia < RELEVANCIA_MIN:
            continue
        if o.data_encerramento is not None and o.data_encerramento < hoje:
            continue
        ops[o.id_controle] = o
    lista = sorted(ops.values(), key=lambda o: (o.data_encerramento is None,
                                                o.data_encerramento or hoje))
    ex.encontrados = len(lista)
    assunto, html = render_resumo(lista, deps.painel_url, _hoje(hoje))
    if _enviar(deps, ex, assunto, html):
        deps.repo.registrar_envio("resumo", len(lista))
    return _finalizar(deps, ex, exige_fonte=False)


# --- produção / CLI ----------------------------------------------------------------

def baixar(url: str) -> bytes:
    r = httpx.get(url, headers={"User-Agent": USER_AGENT}, timeout=60,
                  follow_redirects=True)
    r.raise_for_status()
    return r.content


RAIO_MIN_KM, RAIO_MAX_KM = 10, 600


def raio_vigente(repo: Any, padrao: float) -> float:
    """Raio definido no painel; se não houver (ou for inválido), o do config.yaml."""
    try:
        raio = repo.ler_raio()
    except Exception as e:  # noqa: BLE001 - tabela ainda não criada, rede etc.
        log.warning("raio do painel indisponível (%s); usando %s km", type(e).__name__, padrao)
        return padrao
    if raio is None or not RAIO_MIN_KM <= raio <= RAIO_MAX_KM:
        return padrao
    log.info("raio de busca: %s km (definido no painel)", raio)
    return raio


def montar_deps() -> Deps:
    cfg = carregar_config()
    pncp = PNCP(cfg)
    fontes: list[Fonte] = [FontePNCP(pncp, cfg.uf)]
    if cfg.copasa.ativo:
        fontes.append(FonteCOPASA(cfg.copasa))
    repo = SupabaseRepo(os.environ["SUPABASE_URL"], os.environ["SUPABASE_SERVICE_KEY"])
    painel_url = os.environ.get("PAINEL_URL", "")
    cfg.raio_km = raio_vigente(repo, cfg.raio_km)
    return Deps(
        cfg=cfg, perfil=carregar_perfil(), municipios=carregar_municipios(cfg.raio_km),
        fontes=fontes, pncp=pncp, repo=repo,
        ia_cliente=criar_cliente(), emailer=Emailer.do_ambiente(), baixar=baixar,
        painel_url=painel_url, push=Notificador.do_ambiente(repo, painel_url),
        whatsapp=WhatsApp.do_ambiente(),
    )


def _marcar_falha_avisada() -> None:
    marca = os.environ.get("MONITOR_FALHA_AVISADA")
    if marca:
        with open(marca, "w") as f:
            f.write("1")


def aviso_falha(hoje: datetime, deps: Deps) -> int:
    """Chamado pelo GitHub Actions quando o job falhou (se o próprio job ainda não avisou)."""
    marca = os.environ.get("MONITOR_FALHA_AVISADA")
    if marca and os.path.exists(marca):
        log.info("falha já avisada pelo próprio job")
        return 0
    fluxo = os.environ.get("GITHUB_WORKFLOW", "monitor")
    run = os.environ.get("GITHUB_RUN_URL", "")
    ex = _Execucao("aviso_falha")
    _notificar(deps, ex, f"⚠️ Monitor: '{fluxo}' falhou",
               "A execução parou com erro. Toque para ver o registro.", run or None)
    return 0


def teste_alerta(hoje: datetime, deps: Deps) -> int:
    """Manda um aviso de teste por todos os canais (app e WhatsApp)."""
    if not _canais(deps):
        log.error("nenhum canal configurado (VAPID_PRIVATE_KEY / WHATSAPP_DESTINOS)")
        return 1
    ex = _Execucao("teste_alerta")
    entregues = _notificar(
        deps, ex, "Teste: alertas funcionando ✅",
        f"Você receberá os avisos de novos editais por aqui. ({hoje.astimezone(BRT):%d/%m %H:%M})")
    log.info("teste de alerta: %d destino(s); erros=%s", entregues, ex.erros)
    return 0 if entregues and not ex.erros else 1


JOBS = ("checagem", "varredura", "resumo", "teste_alerta", "aviso_falha")


def _mascarar_segredos() -> None:
    """No GitHub Actions, esconde cada apikey do WhatsApp nos registros (aparecem como ***)."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return
    for item in os.environ.get("WHATSAPP_DESTINOS", "").replace(";", ",").split(","):
        _, _, chave = item.partition(":")
        if chave.strip():
            print(f"::add-mask::{chave.strip()}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m monitor.jobs")
    parser.add_argument("job", choices=JOBS)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, stream=sys.stdout,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx registra a URL inteira (o WhatsApp leva a apikey na URL); o repositório é público
    logging.getLogger("httpx").setLevel(logging.WARNING)
    _mascarar_segredos()
    deps = montar_deps()
    return globals()[args.job](deps.agora(), deps)


if __name__ == "__main__":
    sys.exit(main())
