import pytest

from monitor.whatsapp import URL, WhatsApp, ler_destinos


class Resp:
    def __init__(self, status=200, text="Message queued. You will receive it in a few seconds."):
        self.status_code, self.text = status, text


def test_ler_destinos_aceita_formatos_comuns():
    assert ler_destinos("+55 (37) 99999-0000:abc, 5537988880000:def;") == [
        ("5537999990000", "abc"), ("5537988880000", "def")]
    assert ler_destinos("") == []
    with pytest.raises(ValueError):
        ler_destinos("5537999990000")


def test_envia_para_cada_pessoa_com_titulo_corpo_e_link():
    chamadas = []
    w = WhatsApp([("5537999990000", "k1"), ("5537988880000", "k2")],
                 get=lambda url, p: chamadas.append((url, p)) or Resp())
    assert w.enviar("1 edital novo", "Divinópolis: água", "https://painel#op=x") == (2, [])
    assert chamadas[0][0] == URL
    p = chamadas[0][1]
    assert p["phone"] == "+5537999990000" and p["apikey"] == "k1"
    assert p["text"] == "*1 edital novo*\nDivinópolis: água\nhttps://painel#op=x"


def test_falha_de_um_numero_nao_impede_os_outros_e_nao_vaza_apikey():
    def get(url, p):
        if p["apikey"] == "segredo1":
            raise ConnectionError(f"falhou {url}?apikey={p['apikey']}")
        if p["apikey"] == "segredo2":
            return Resp(200, "APIKey is invalid")
        return Resp()
    w = WhatsApp([("5537111110001", "segredo1"), ("5537111110002", "segredo2"),
                  ("5537111110003", "ok")], get=get)
    entregues, erros = w.enviar("t", "c")
    assert entregues == 1 and len(erros) == 2
    assert all("segredo" not in e and "5537111" not in e for e in erros)
    assert "…0001" in erros[0] and "…0002" in erros[1]


def test_do_ambiente(monkeypatch):
    monkeypatch.delenv("WHATSAPP_DESTINOS", raising=False)
    assert WhatsApp.do_ambiente() is None
    monkeypatch.setenv("WHATSAPP_DESTINOS", "5537999990000:k")
    assert WhatsApp.do_ambiente().destinos == [("5537999990000", "k")]
