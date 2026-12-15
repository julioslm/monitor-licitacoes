"""Cliente da API de Consultas do PNCP (v1).

NOTA: validar em produção. pncp.gov.br não era alcançável no ambiente de
desenvolvimento; endpoints, parâmetros e as fixtures de tests/fixtures foram
montados a partir do schema documentado da API (Swagger), não de respostas
reais. Conferir com uma chamada real (máquina/Actions com acesso) e ajustar.
"""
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
PAUSA = 0.5
MAX_PAGINAS = 200  # trava de segurança contra paginação infinita
TAMANHO_PAGINA = 50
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
    link = d.get("linkSistemaOrigem") or f"https://pncp.gov.br/app/editais/{cnpj}/{ano}/{seq}"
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

    def _get(self, url: str, params: dict | None = None) -> httpx.Response:
        """GET com pausa, 3 tentativas e backoff em 5xx/erros de conexão."""
        ultimo = None
        for tentativa in range(TENTATIVAS):
            self._sleep(PAUSA if tentativa == 0 else PAUSA * 2 ** tentativa)
            try:
                r = self.client.get(url, params=params)
            except httpx.TransportError as e:
                ultimo = e
                continue
            if r.status_code >= 500:
                ultimo = f"HTTP {r.status_code}"
                continue
            return r
        raise FonteIndisponivel(f"{url}: {ultimo}")

    def listar_abertas(self, uf: str, data_final: date) -> Iterator[Contratacao]:
        for modalidade in self.modalidades:
            pagina = 1
            while True:
                r = self._get(f"{BASE_CONSULTA}/v1/contratacoes/proposta", {
                    "dataFinal": data_final.strftime("%Y%m%d"),
                    "codigoModalidadeContratacao": modalidade,
                    "uf": uf, "pagina": pagina, "tamanhoPagina": TAMANHO_PAGINA})
                if r.status_code == 204 or r.status_code >= 400:
                    if r.status_code >= 400:
                        raise FonteIndisponivel(f"HTTP {r.status_code} em {r.url}")
                    break
                try:
                    corpo = r.json()
                except ValueError:
                    raise FonteIndisponivel(f"resposta inválida em {r.url}")
                itens = corpo.get("data") or []
                if not itens:
                    break
                for item in itens:
                    try:
                        yield _contratacao(item)
                    except (KeyError, TypeError, ValueError):
                        continue  # item malformado: ignora e segue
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
