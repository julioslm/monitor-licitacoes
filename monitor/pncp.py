"""Cliente da API de Consultas do PNCP (v1).

NOTA: validar em produção. pncp.gov.br não era alcançável no ambiente de
desenvolvimento; endpoints, parâmetros e as fixtures de tests/fixtures foram
montados a partir do schema documentado da API (Swagger), não de respostas
reais. Conferir com uma chamada real (máquina/Actions com acesso) e ajustar.
"""
import logging
import re
import time
from collections.abc import Callable, Iterator
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx

from monitor.config import Config
from monitor.modelos import Arquivo, Contratacao

BASE_CONSULTA = "https://pncp.gov.br/api/consulta"
BASE_PNCP = "https://pncp.gov.br/api/pncp"
TZ = ZoneInfo("America/Sao_Paulo")
USER_AGENT = "monitor-licitacoes/1.0"
TENTATIVAS = 3
TENTATIVAS_429 = 6
BACKOFF_429 = (5, 10, 20, 40, 60)
MAX_PAGINAS = 200  # trava de segurança contra paginação infinita
TAMANHO_PAGINA = 50
log = logging.getLogger("monitor.pncp")
_RE_ID = re.compile(r"^(\d+)-\d+-(\d+)/(\d{4})$")


class FonteIndisponivel(Exception):
    """PNCP fora do ar ou respondendo erro de forma persistente."""


def _dt(valor) -> datetime | None:
    if not valor:
        return None
    try:
        d = datetime.fromisoformat(str(valor))
    except ValueError:
        return None
    return d.replace(tzinfo=TZ) if d.tzinfo is None else d.astimezone(TZ)


def _contratacao(d: dict) -> Contratacao:
    org = d.get("orgaoEntidade") or {}
    uni = d.get("unidadeOrgao") or {}
    cnpj, ano, seq = org.get("cnpj"), d.get("anoCompra"), d.get("sequencialCompra")
    link = (d.get("linkSistemaOrigem") or "").strip()
    if not link:
        link = f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}"
    elif "://" not in link:
        link = "https://" + link
    valor = d.get("valorTotalEstimado")
    return Contratacao(
        id_controle=d["numeroControlePNCP"],
        cnpj=cnpj,
        ano=ano,
        sequencial=seq,
        orgao=org.get("razaoSocial"),
        municipio_ibge=str(uni["codigoIbge"]) if uni.get("codigoIbge") is not None else None,
        municipio_nome=uni.get("municipioNome"),
        modalidade=d.get("modalidadeNome"),
        objeto=d.get("objetoCompra"),
        valor_estimado=float(valor) if valor is not None else None,
        data_publicacao=_dt(d.get("dataPublicacaoPncp")),
        data_abertura=_dt(d.get("dataAberturaProposta")),
        data_encerramento=_dt(d.get("dataEncerramentoProposta")),
        situacao=d.get("situacaoCompraNome"),
        link_origem=link,
    )


class PNCP:
    def __init__(self, cfg: Config, client: httpx.Client | None = None,
                 sleep: Callable[[float], None] = time.sleep):
        self.modalidades = cfg.pncp.modalidades
        self.client = client or httpx.Client(
            timeout=30, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
        self._sleep = sleep
        self.pausa = cfg.pncp.pausa_s
        self.erros: list[str] = []  # falhas por modalidade da última listar_abertas

    def _get(self, url: str, params: dict | None = None) -> httpx.Response:
        """GET com pausa; retenta 5xx/conexão (3x) e 429 (até 6x, Retry-After ou backoff)."""
        ultimo = None
        espera = self.pausa
        tentativa = 0
        while True:
            self._sleep(espera)
            espera = self.pausa
            limite = TENTATIVAS
            try:
                r = self.client.get(url, params=params)
            except httpx.TransportError as e:
                ultimo = e
            else:
                if r.status_code == 429:
                    limite = TENTATIVAS_429
                    ultimo = "HTTP 429"
                    try:
                        espera = float(r.headers["Retry-After"])
                    except (KeyError, ValueError):
                        espera = BACKOFF_429[min(tentativa, len(BACKOFF_429) - 1)]
                elif r.status_code >= 500:
                    ultimo = f"HTTP {r.status_code}"
                else:
                    return r
            tentativa += 1
            if ultimo == "HTTP 429":
                limite = TENTATIVAS_429
            if tentativa >= limite:
                raise FonteIndisponivel(f"{url}: {ultimo}")
            if not (ultimo == "HTTP 429"):
                espera = self.pausa * 2 ** tentativa

    def listar_abertas(self, uf: str, data_final: date) -> Iterator[Contratacao]:
        """Propostas abertas de todas as modalidades.

        Falha numa modalidade é registrada em `self.erros` e as demais seguem;
        só levanta FonteIndisponivel se todas falharem.
        """
        self.erros = []
        for modalidade in self.modalidades:
            try:
                yield from self._listar_modalidade(uf, data_final, modalidade)
            except FonteIndisponivel as e:
                msg = f"modalidade {modalidade}: {e}"
                log.warning("PNCP %s", msg)
                self.erros.append(msg)
        if self.modalidades and len(self.erros) == len(self.modalidades):
            raise FonteIndisponivel("todas as modalidades falharam: " + "; ".join(self.erros))

    def _listar_modalidade(self, uf: str, data_final: date,
                           modalidade: int) -> Iterator[Contratacao]:
        pagina = 1
        while True:
            r = self._get(f"{BASE_CONSULTA}/v1/contratacoes/proposta", {
                "dataFinal": data_final.strftime("%Y%m%d"),
                "codigoModalidadeContratacao": modalidade,
                "uf": uf, "pagina": pagina, "tamanhoPagina": TAMANHO_PAGINA})
            if r.status_code == 204:
                break
            if r.status_code >= 400:
                raise FonteIndisponivel(f"HTTP {r.status_code} em {r.url}")
            try:
                corpo = r.json()
            except ValueError:
                raise FonteIndisponivel(f"resposta inválida em {r.url}")
            itens = corpo.get("data") or []
            if not itens:
                break
            convertidos: list[Contratacao] = []
            ruins, primeiro = 0, None
            for item in itens:
                try:
                    convertidos.append(_contratacao(item))
                except (KeyError, TypeError, ValueError, AttributeError) as e:
                    ruins += 1
                    primeiro = primeiro or f"{type(e).__name__}: {e}"
            if ruins:
                if not convertidos:
                    raise FonteIndisponivel(
                        f"formato do PNCP mudou: {ruins} item(ns) sem conversão em "
                        f"{r.url} (primeiro erro: {primeiro})")
                log.warning("PNCP: %d item(ns) malformado(s) ignorado(s) na modalidade "
                            "%s, página %d (primeiro erro: %s)",
                            ruins, modalidade, pagina, primeiro)
            yield from convertidos
            if (corpo.get("numeroPagina") or pagina) >= (corpo.get("totalPaginas") or 1):
                break
            pagina += 1
            if pagina > MAX_PAGINAS:
                break

    def buscar(self, id_controle: str) -> Contratacao | None:
        m = _RE_ID.match(id_controle)
        if not m:
            raise ValueError(f"numeroControlePNCP inválido: {id_controle}")
        cnpj, seq, ano = m.group(1), int(m.group(2)), int(m.group(3))
        r = self._get(f"{BASE_CONSULTA}/v1/orgaos/{cnpj}/compras/{ano}/{seq}")
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise FonteIndisponivel(f"HTTP {r.status_code} em {r.url}")
        return _contratacao(r.json())

    def listar_arquivos(self, c: Contratacao) -> list[Arquivo]:
        r = self._get(f"{BASE_PNCP}/v1/orgaos/{c.cnpj}/compras/{c.ano}/{c.sequencial}/arquivos")
        if r.status_code in (204, 404):
            return []
        if r.status_code >= 400:
            raise FonteIndisponivel(f"HTTP {r.status_code} em {r.url}")
        return [Arquivo(nome=a.get("titulo") or "", url=a["url"], tipo=a.get("tipoDocumentoNome"))
                for a in r.json() if a.get("url")]
