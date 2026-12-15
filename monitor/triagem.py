"""Triagem por palavras-chave: classifica o objeto de uma contratação em categorias."""
import re
import unicodedata
from functools import lru_cache

from monitor.config import Config


def _sem_acento(texto: str) -> str:
    nfd = unicodedata.normalize("NFD", texto)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


def _eh_sigla(termo: str) -> bool:
    """Siglas: até 4 letras, todas maiúsculas (ETA, ETE, LAS, RCA...)."""
    return len(termo) <= 4 and termo.isalpha() and termo.isupper()


@lru_cache(maxsize=None)
def _padrao(termo: str) -> re.Pattern:
    base = re.escape(_sem_acento(termo.strip()))
    if _eh_sigla(termo):
        return re.compile(rf"(?<!\w){base}(?!\w)")
    base = re.sub(r"(\\ )+", r"\\s+", base)
    return re.compile(rf"(?<!\w){base}(?:s|es)?(?!\w)", re.IGNORECASE)


def _casa(termo: str, original: str, normalizado: str) -> bool:
    alvo = original if _eh_sigla(termo) else normalizado
    return _padrao(termo).search(alvo) is not None


def classificar(texto: str, cfg: Config) -> set[str]:
    """Categorias que casam com o texto; vazio = irrelevante.

    Um termo de exclusão zera o resultado, exceto quando algum termo forte
    (serviço típico do laboratório) também está presente.
    """
    original = _sem_acento(texto or "")
    normalizado = original.lower()
    forte = any(_casa(t, original, normalizado) for t in cfg.termos_fortes)
    if not forte and any(_casa(t, original, normalizado) for t in cfg.exclusoes):
        return set()
    return {
        cat
        for cat, termos in cfg.palavras.items()
        if any(_casa(t, original, normalizado) for t in termos)
    }
