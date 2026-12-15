"""Baixa os arquivos do edital e extrai o texto (PDF, ZIP, OCR como fallback)."""
import io
import logging
import unicodedata
import zipfile
from collections.abc import Callable

from pypdf import PdfReader

from monitor.modelos import Arquivo, TextoEdital

log = logging.getLogger(__name__)

MIN_CHARS_PDF = 200
PRIORIDADE = ("edital", "termo de referencia")


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _prioridade(nome: str) -> int:
    n = _norm(nome)
    return 0 if any(p in n for p in PRIORIDADE) else 1


def _texto_pdf(dados: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(dados))
        return "\n".join((p.extract_text() or "") for p in reader.pages).strip()
    except Exception as e:  # PDF corrompido/criptografado
        log.warning("falha ao ler PDF: %s", e)
        return ""


def _ocr_pdf(dados: bytes) -> str:
    from pdf2image import convert_from_bytes
    import pytesseract

    paginas = convert_from_bytes(dados, dpi=200)
    return "\n".join(pytesseract.image_to_string(p, lang="por") for p in paginas).strip()


def _pdfs(nome: str, dados: bytes) -> list[tuple[str, bytes]]:
    """Expande o arquivo em PDFs (ZIP -> PDFs internos); outros tipos são ignorados."""
    n = nome.lower()
    if n.endswith(".zip") or dados[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(dados)) as z:
                itens = [(i.filename, z.read(i)) for i in z.infolist()
                         if not i.is_dir() and i.filename.lower().endswith(".pdf")]
        except Exception as e:
            log.warning("ZIP inválido %s: %s", nome, e)
            return []
        return sorted(itens, key=lambda x: _prioridade(x[0]))
    if n.endswith(".pdf") or dados[:5] == b"%PDF-":
        return [(nome, dados)]
    return []


def extrair_texto(arquivos: list[Arquivo], baixar: Callable[[str], bytes],
                  max_chars: int = 60000) -> TextoEdital:
    partes: list[str] = []
    usou_ocr = False
    for arq in sorted(arquivos, key=lambda a: _prioridade(a.nome)):
        try:
            dados = baixar(arq.url)
        except Exception as e:
            log.warning("falha ao baixar %s: %s", arq.url, e)
            continue
        for nome, pdf in _pdfs(arq.nome, dados):
            texto = _texto_pdf(pdf)
            if len(texto) < MIN_CHARS_PDF:
                try:
                    ocr = _ocr_pdf(pdf)
                except Exception as e:
                    log.warning("OCR indisponível/falhou em %s: %s", nome, e)
                    ocr = ""
                if len(ocr) > len(texto):
                    texto, usou_ocr = ocr, True
            if texto:
                partes.append(texto)
    texto = "\n\n".join(partes)[:max_chars]
    if not texto:
        return TextoEdital(texto="", fonte="objeto")
    return TextoEdital(texto=texto, fonte="ocr" if usou_ocr else "pdf")
