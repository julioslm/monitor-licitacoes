"""Notificações nativas (Web Push) para os computadores/celulares que ativaram alertas no painel."""
import json
import logging
import os
from urllib.parse import urlsplit
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

TTL_S = 24 * 3600  # o serviço de push guarda a mensagem por até 1 dia (PC desligado)
EXPIRADA = {404, 410}  # inscrição cancelada/expirada: remove da tabela


def _webpush_padrao(**kw) -> None:
    from pywebpush import webpush

    webpush(**kw)


class Notificador:
    """Envia a mesma notificação a todas as inscrições de `push_inscricoes`."""

    def __init__(self, repo: Any, chave_privada: str, contato: str,
                 webpush: Callable[..., None] = _webpush_padrao) -> None:
        self.repo = repo
        self.chave_privada = chave_privada
        self.contato = contato
        self.webpush = webpush

    def enviar(self, titulo: str, corpo: str, url: str = "") -> tuple[int, list[str]]:
        """Devolve (entregues, erros). Erros não interrompem os demais envios."""
        dados = json.dumps({"titulo": titulo, "corpo": corpo, "url": url}, ensure_ascii=False)
        entregues, erros = 0, []
        for insc in self.repo.listar_push():
            try:
                self.webpush(
                    subscription_info={"endpoint": insc["endpoint"],
                                       "keys": {"p256dh": insc["p256dh"], "auth": insc["auth"]}},
                    data=dados, vapid_private_key=self.chave_privada,
                    vapid_claims={"sub": self.contato}, ttl=TTL_S)
                entregues += 1
            except Exception as e:  # noqa: BLE001
                status = getattr(getattr(e, "response", None), "status_code", None)
                if status in EXPIRADA:
                    self.repo.remover_push(insc["endpoint"])
                    log.info("push: inscrição expirada removida")
                else:
                    erros.append(f"push falhou ({status or type(e).__name__})")
        return entregues, erros

    @classmethod
    def do_ambiente(cls, repo: Any, painel_url: str) -> "Notificador | None":
        chave = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
        if not chave:
            log.info("push desativado: VAPID_PRIVATE_KEY não definido")
            return None
        # "sub" do VAPID: só a origem (https://host), sem caminho
        u = urlsplit(painel_url)
        contato = f"https://{u.netloc}" if u.scheme == "https" and u.netloc else "https://github.com"
        return cls(repo, chave, contato)
