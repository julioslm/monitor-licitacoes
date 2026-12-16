"""Montagem e envio dos e-mails de resumo e alerta (Resend)."""
import os
from datetime import date

import httpx
from jinja2 import Environment, PackageLoader, select_autoescape

from monitor.modelos import Oportunidade
from monitor.prazos import BRT

RESEND_URL = "https://api.resend.com/emails"
REMETENTE_PADRAO = "Monitor de Licitações <onboarding@resend.dev>"
ORDEM = [("agua", "Água"), ("licenciamento", "Licenciamento"), ("ambiental", "Ambiental")]

_env = Environment(
    loader=PackageLoader("monitor", "templates"),
    autoescape=select_autoescape(["html", "xml", "j2"], default=True),
)


class ErroEnvio(Exception):
    pass


def _brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _item(o: Oportunidade) -> dict:
    if o.regional:
        dist = "regional"
    elif o.dist_km is not None:
        dist = f"{round(o.dist_km)} km"
    else:
        dist = ""
    if o.data_encerramento:
        prazo = "Propostas até " + o.data_encerramento.astimezone(BRT).strftime("%d/%m %H:%M")
    else:
        prazo = "prazo não informado"
    if o.aderencia_faixa and o.aderencia_faixa != "Sem dados":
        ader = f"Aderência LabPlan: {o.aderencia_faixa} {o.aderencia_pct}%"
    else:
        ader = "Aderência LabPlan: Sem dados"
    return {
        "orgao": o.orgao, "cidade": o.municipio_exibicao or o.municipio_nome,
        "distancia": dist, "objeto": o.objeto,
        "valor": _brl(o.valor_estimado) if o.valor_estimado is not None else "não informado",
        "prazo": prazo, "aderencia": ader, "link": o.link_origem,
    }


def _grupos(ops: list[Oportunidade]) -> list[tuple[str, list[dict]]]:
    baldes: dict[str, list[dict]] = {k: [] for k, _ in ORDEM}
    outros: list[dict] = []
    for o in ops:
        chave = next((k for k, _ in ORDEM if k in o.categorias), None)
        (baldes[chave] if chave else outros).append(_item(o))
    grupos = [(nome, baldes[k]) for k, nome in ORDEM if baldes[k]]
    if outros:
        grupos.append(("Outros", outros))
    return grupos


def render_resumo(ops: list[Oportunidade], painel_url: str, hoje: date) -> tuple[str, str]:
    assunto = f"Licitações ambientais – resumo de {hoje:%d/%m/%Y} ({len(ops)} oportunidades)"
    html = _env.get_template("resumo.html.j2").render(
        grupos=_grupos(ops), painel_url=painel_url, hoje=hoje)
    return assunto, html


def render_alerta(ops: list[Oportunidade], painel_url: str,
                  motivo: str = "antes do próximo resumo") -> tuple[str, str]:
    assunto = f"URGENTE: {len(ops)} licitação(ões) encerram {motivo}"
    html = _env.get_template("alerta.html.j2").render(
        itens=[_item(o) for o in ops], painel_url=painel_url, motivo=motivo)
    return assunto, html


class Emailer:
    def __init__(self, api_key: str, destino: str, remetente: str = REMETENTE_PADRAO,
                 http: httpx.Client | None = None):
        self.api_key = api_key
        self.destino = destino
        self.remetente = remetente
        self.http = http or httpx.Client(timeout=30)

    @property
    def destinos(self) -> list[str]:
        """EMAIL_DESTINO aceita vários endereços separados por vírgula ou ponto e vírgula."""
        return [e.strip() for e in self.destino.replace(";", ",").split(",") if e.strip()]

    @classmethod
    def do_ambiente(cls) -> "Emailer":
        return cls(os.environ["RESEND_API_KEY"], os.environ["EMAIL_DESTINO"],
                   os.environ.get("EMAIL_REMETENTE") or REMETENTE_PADRAO)

    def enviar(self, assunto: str, html: str) -> None:
        r = self.http.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"from": self.remetente, "to": self.destinos,
                  "subject": assunto, "html": html},
        )
        if not r.is_success:
            raise ErroEnvio(f"Resend HTTP {r.status_code}: {r.text[:200]}")
