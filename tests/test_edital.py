import io
import shutil
import zipfile

import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from monitor import edital
from monitor.edital import extrair_texto
from monitor.modelos import Arquivo


def pdf_texto(texto: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 800
    for linha in texto.split("\n"):
        c.drawString(40, y, linha)
        y -= 14
    c.save()
    return buf.getvalue()


def pdf_vazio() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.rect(50, 50, 100, 100)  # sem texto: simula página escaneada
    c.save()
    return buf.getvalue()


def arq(nome):
    return Arquivo(nome=nome, url=f"http://x/{nome}")


LONGO = "Monitoramento da qualidade da agua e efluentes. " * 10


def test_pdf_texto():
    r = extrair_texto([arq("a.pdf")], lambda u: pdf_texto(LONGO))
    assert r.fonte == "pdf"
    assert "qualidade da agua" in r.texto


def test_zip_com_varios_pdfs_prioriza_edital():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("anexo.pdf", pdf_texto("ANEXO " * 60))
        z.writestr("Edital_Pregao.pdf", pdf_texto("EDITAL " * 60))
        z.writestr("notas.docx", b"lixo")
    r = extrair_texto([arq("pacote.zip")], lambda u: buf.getvalue())
    assert r.fonte == "pdf"
    assert r.texto.index("EDITAL") < r.texto.index("ANEXO")


def test_prioriza_arquivo_termo_de_referencia_com_acento():
    dados = {
        "http://x/outro.pdf": pdf_texto("OUTRO " * 60),
        "http://x/Termo de Referência.pdf": pdf_texto("TERMO " * 60),
    }
    r = extrair_texto([arq("outro.pdf"), arq("Termo de Referência.pdf")], lambda u: dados[u])
    assert r.texto.index("TERMO") < r.texto.index("OUTRO")


def test_falha_de_download_pula_arquivo():
    def baixar(u):
        if u.endswith("ruim.pdf"):
            raise RuntimeError("boom")
        return pdf_texto(LONGO)

    r = extrair_texto([arq("ruim.pdf"), arq("bom.pdf"), arq("x.docx")], baixar)
    assert r.fonte == "pdf" and "agua" in r.texto


def test_sem_arquivos_fonte_objeto():
    r = extrair_texto([], lambda u: b"")
    assert r.texto == "" and r.fonte == "objeto"


def test_corta_no_limite():
    r = extrair_texto([arq("a.pdf")], lambda u: pdf_texto(LONGO), max_chars=100)
    assert len(r.texto) == 100


def test_texto_curto_aciona_ocr(monkeypatch):
    chamadas = []
    monkeypatch.setattr(edital, "_ocr_pdf", lambda b: chamadas.append(1) or "TEXTO OCR " * 30)
    r = extrair_texto([arq("a.pdf")], lambda u: pdf_vazio())
    assert chamadas and r.fonte == "ocr" and "TEXTO OCR" in r.texto


def test_texto_longo_nao_aciona_ocr(monkeypatch):
    monkeypatch.setattr(edital, "_ocr_pdf", lambda b: pytest.fail("OCR não deveria rodar"))
    assert extrair_texto([arq("a.pdf")], lambda u: pdf_texto(LONGO)).fonte == "pdf"


def test_escaneado_sem_ocr_disponivel_cai_para_objeto(monkeypatch):
    def falha(b):
        raise RuntimeError("tesseract ausente")

    monkeypatch.setattr(edital, "_ocr_pdf", falha)
    r = extrair_texto([arq("a.pdf")], lambda u: pdf_vazio())
    assert r.texto == "" and r.fonte == "objeto"


def test_pdf_corrompido_nao_quebra():
    r = extrair_texto([arq("a.pdf")], lambda u: b"nao e pdf")
    assert r.fonte == "objeto"


@pytest.mark.skipif(not shutil.which("tesseract"), reason="tesseract ausente")
def test_pdf_escaneado_usa_ocr():
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (1600, 400), "white")
    ImageDraw.Draw(img).text((50, 150), "MONITORAMENTO DE AGUA", fill="black",
                             font=ImageFont.load_default(size=60))
    buf = io.BytesIO()
    img.save(buf, "PDF")
    r = extrair_texto([arq("scan.pdf")], lambda u: buf.getvalue())
    assert r.fonte == "ocr" and "AGUA" in r.texto.upper()
