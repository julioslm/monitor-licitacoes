"""Municípios de MG com a distância até Divinópolis (o raio é filtrado na carga)."""
import csv
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

from pydantic import BaseModel

CSV_PATH = Path(__file__).parent / "data" / "municipios_mg.csv"


class Municipio(BaseModel):
    codigo_ibge: str
    nome: str
    lat: float
    lon: float
    dist_km: float


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0088
    p1, p2 = radians(lat1), radians(lat2)
    dphi, dlmb = p2 - p1, radians(lon2 - lon1)
    a = sin(dphi / 2) ** 2 + cos(p1) * cos(p2) * sin(dlmb / 2) ** 2
    return 2 * r * asin(sqrt(a))


def carregar_municipios(raio_km: float | None = None,
                        path: str | Path = CSV_PATH) -> dict[str, Municipio]:
    """Municípios a até `raio_km` do centro (todos de MG se None)."""
    with open(path, encoding="utf-8", newline="") as f:
        todos = {
            row["codigo_ibge"]: Municipio(
                codigo_ibge=row["codigo_ibge"],
                nome=row["nome"],
                lat=float(row["lat"]),
                lon=float(row["lon"]),
                dist_km=float(row["dist_km"]),
            )
            for row in csv.DictReader(f)
        }
    if raio_km is None:
        return todos
    return {k: m for k, m in todos.items() if m.dist_km <= raio_km}
