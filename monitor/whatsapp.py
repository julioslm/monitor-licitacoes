"""Alertas por WhatsApp via CallMeBot (gratuito, uso pessoal).

Cada pessoa ativa uma vez no celular (ver README) e recebe uma apikey.
Secret WHATSAPP_DESTINOS: "5537999990000:1234567,5537988880000:7654321"
(número com DDI 55 + DDD, dois-pontos, apikey; vírgula entre pessoas).
"""
import logging
import os
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

URL = "https://api.callmebot.com/whatsapp.php"


def _get_padrao(url: str, params: dict[str, str]) -> Any:
    import httpx

    return httpx.get(url, params=params, timeout=30)


def ler_destinos(texto: str) -> list[tuple[str, str]]:
    destinos = []
    for item in texto.replace(";", ",").split(","):
        item = item.strip()
        if not item:
            continue
        fone, sep, chave = item.partition(":")
        fone = "".join(c for c in fone if c.isdigit())
        if not sep or not fone or not chave.strip():
            raise ValueError("WHATSAPP_DESTINOS: use o formato numero:apikey,numero:apikey")
        destinos.append((fone, chave.strip()))
    return destinos


def _final(fone: str) -> str:
    return f"…{fone[-4:]}"  # nunca grava número completo nem apikey nos logs


class WhatsApp:
    def __init__(self, destinos: list[tuple[str, str]],
                 get: Callable[[str, dict[str, str]], Any] = _get_padrao) -> None:
        self.destinos = destinos
        self.get = get

    def enviar(self, titulo: str, corpo: str, url: str = "") -> tuple[int, list[str]]:
        texto = "\n".join(p for p in (f"*{titulo}*", corpo, url) if p)
        entregues, erros = 0, []
        for fone, chave in self.destinos:
            try:
                r = self.get(URL, {"phone": f"+{fone}", "text": texto, "apikey": chave})
                corpo_resp = (getattr(r, "text", "") or "").lower()
                if r.status_code >= 400 or "invalid" in corpo_resp:
                    erros.append(f"whatsapp {_final(fone)}: recusado (HTTP {r.status_code})")
                    continue
                entregues += 1
            except Exception as e:  # noqa: BLE001 - mensagem sem a URL (que leva a apikey)
                erros.append(f"whatsapp {_final(fone)}: {type(e).__name__}")
        log.info("whatsapp '%s': %d de %d", titulo, entregues, len(self.destinos))
        return entregues, erros

    @classmethod
    def do_ambiente(cls) -> "WhatsApp | None":
        destinos = ler_destinos(os.environ.get("WHATSAPP_DESTINOS", ""))
        return cls(destinos) if destinos else None
