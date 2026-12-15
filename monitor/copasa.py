"""Leitor do portal de licitações da COPASA (fonte isolada).

Seletores sintéticos — validar com o HTML real antes de ativar (copasa.ativo: true).

O portal da COPASA não era alcançável no ambiente de desenvolvimento; os
seletores CSS padrão (config.yaml, seção `copasa`) e a fixture
tests/fixtures/copasa_lista.html são inventados. Se a página não tiver itens
ou algum item vier sem número/objeto, levanta FonteIndisponivel para a deriva
aparecer em `execucoes` em vez de passar em silêncio. A região é decidida
depois, pela regra "regional" (monitor.regiao); aqui município fica vazio.
"""
import re
import time
from collections.abc import Iterator
from datetime import date, datetime
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from monitor.config import CopasaConfig
from monitor.modelos import Contratacao
from monitor.pncp import TENTATIVAS, USER_AGENT, FonteIndisponivel
from monitor.prazos import BRT

CNPJ_COPASA = "17281106000103"
MSG_MUDOU = "estrutura da página da COPASA mudou"
_RE_DATA = re.compile(r"(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?")


def _data(texto: str) -> datetime | None:
    m = _RE_DATA.search(texto or "")
    if not m:
        return None
    d, mo, a, h, mi = m.groups()
    try:
        if h is None:  # só a data: vale até o fim do dia-limite
            return datetime(int(a), int(mo), int(d), 23, 59, 59, tzinfo=BRT)
        return datetime(int(a), int(mo), int(d), int(h), int(mi), tzinfo=BRT)
    except ValueError:
        return None


def _ano_seq(numero: str, hoje: date) -> tuple[int, int]:
    """Melhor esforço (campos obrigatórios do modelo); o id real é o número."""
    anos = re.findall(r"(?<!\d)(20\d{2})(?!\d)", numero)
    ano = int(anos[0]) if anos else hoje.year
    nums = [int(n) for n in re.findall(r"\d+", numero) if int(n) != ano]
    return ano, (nums[-1] if nums else 0)


def _txt(el) -> str:
    return " ".join(el.get_text(" ", strip=True).split()) if el else ""


class FonteCOPASA:
    nome = "COPASA"

    def __init__(self, cfg: CopasaConfig, http: httpx.Client | None = None,
                 pausa: float = 0.5):
        self.cfg, self.http, self.pausa = cfg, http, pausa

    def _baixar(self) -> str:
        ultimo: Exception | str = ""
        for i in range(TENTATIVAS):
            if i:
                time.sleep(self.pausa * 2 ** i)
            try:
                get = self.http.get if self.http is not None else httpx.get
                r = get(self.cfg.url, headers={"User-Agent": USER_AGENT},
                        timeout=30, follow_redirects=True)
            except httpx.HTTPError as e:
                ultimo = e
                continue
            if r.status_code >= 500:
                ultimo = f"HTTP {r.status_code}"
                continue
            if r.status_code >= 400:
                raise FonteIndisponivel(f"COPASA HTTP {r.status_code} em {self.cfg.url}")
            return r.text
        raise FonteIndisponivel(f"COPASA {self.cfg.url}: {ultimo}")

    def listar(self, hoje: date) -> Iterator[Contratacao]:
        sel = self.cfg.seletores
        soup = BeautifulSoup(self._baixar(), "html.parser")
        itens = soup.select(sel["item"])
        if not itens:
            raise FonteIndisponivel(MSG_MUDOU)
        resultado = []
        for it in itens:
            numero = _txt(it.select_one(sel["numero"]))
            objeto = _txt(it.select_one(sel["objeto"]))
            if not numero or not objeto:
                raise FonteIndisponivel(MSG_MUDOU)
            a = it.select_one(sel["link"])
            href = a.get("href") if a else None
            ano, seq = _ano_seq(numero, hoje)
            resultado.append(Contratacao(
                id_controle=f"COPASA-{numero}", cnpj=CNPJ_COPASA, ano=ano,
                sequencial=seq, orgao="COPASA", objeto=objeto, fonte="COPASA",
                data_encerramento=_data(_txt(it.select_one(sel["data"]))),
                link_origem=urljoin(self.cfg.url, href) if href else None))
        yield from resultado  # só emite se a página toda estiver íntegra
