import json
from types import SimpleNamespace

from monitor.push import Notificador
from monitor.repo import FakeRepo


class ErroPush(Exception):
    def __init__(self, status):
        super().__init__(f"HTTP {status}")
        self.response = SimpleNamespace(status_code=status)


def insc(n):
    return {"endpoint": f"https://push/{n}", "p256dh": f"p{n}", "auth": f"a{n}"}


def test_envia_para_todos_remove_expirados_e_junta_erros():
    repo = FakeRepo()
    repo.push = [insc(1), insc(2), insc(3)]
    chamadas = []

    def webpush(**kw):
        chamadas.append(kw)
        ep = kw["subscription_info"]["endpoint"]
        if ep.endswith("/2"):
            raise ErroPush(410)
        if ep.endswith("/3"):
            raise ErroPush(500)

    n = Notificador(repo, "chave", "https://painel", webpush=webpush)
    entregues, erros = n.enviar("Título", "Corpo", "https://painel")
    assert entregues == 1 and erros == ["push falhou (500)"]
    assert [p["endpoint"] for p in repo.listar_push()] == ["https://push/1", "https://push/3"]
    kw = chamadas[0]
    assert kw["subscription_info"] == {"endpoint": "https://push/1", "keys": {"p256dh": "p1", "auth": "a1"}}
    assert json.loads(kw["data"]) == {"titulo": "Título", "corpo": "Corpo", "url": "https://painel"}
    assert kw["vapid_private_key"] == "chave" and kw["vapid_claims"] == {"sub": "https://painel"}


def test_sem_chave_push_fica_desativado(monkeypatch):
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    assert Notificador.do_ambiente(FakeRepo(), "https://painel") is None
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "k")
    assert Notificador.do_ambiente(FakeRepo(), "").contato == "https://github.com"
    assert Notificador.do_ambiente(FakeRepo(), "https://x.github.io/app/").contato == "https://x.github.io"
