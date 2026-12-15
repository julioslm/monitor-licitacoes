"""Decide se uma contratação está na região de interesse."""
import re

from pydantic import BaseModel

from monitor.modelos import Contratacao
from monitor.municipios import Municipio
from monitor.triagem import _sem_acento


class Localizacao(BaseModel):
    municipio_nome: str
    dist_km: float | None
    regional: bool


def _norm(texto: str) -> str:
    return re.sub(r"\s+", " ", _sem_acento(texto or "").lower())


def _cita(nome: str, texto: str) -> bool:
    """Palavra inteira, sem acento/caixa. Nomes de uma só palavra com até 4
    letras (Luz, Fama, Ibiá) são comuns demais: só valem com contexto
    explícito ("/MG", "-MG", "município de", "cidade de")."""
    n = re.escape(_norm(nome))
    base = rf"(?<!\w){n}(?!\w)"
    if " " not in nome.strip() and len(nome.strip()) <= 4:
        ctx = (
            rf"(?:municipio|cidade) de {n}(?!\w)"
            rf"|(?<!\w){n}\s*[/-]\s*mg(?!\w)"
        )
        return re.search(ctx, texto) is not None
    return re.search(base, texto) is not None


def na_regiao(
    c: Contratacao, texto_extra: str, municipios: dict[str, Municipio]
) -> Localizacao | None:
    """Órgão em município do raio -> regional=False. Senão, se objeto/texto_extra
    cita município do raio -> regional=True com a menor distância citada.
    Caso contrário None."""
    m = municipios.get(c.municipio_ibge or "")
    if m is not None:
        return Localizacao(municipio_nome=m.nome, dist_km=m.dist_km, regional=False)
    texto = _norm(f"{c.objeto or ''} {texto_extra or ''}")
    citados = [m for m in municipios.values() if _cita(m.nome, texto)]
    if not citados:
        return None
    mais_perto = min(citados, key=lambda m: m.dist_km)
    return Localizacao(
        municipio_nome=mais_perto.nome, dist_km=mais_perto.dist_km, regional=True
    )
