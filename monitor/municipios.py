"""Municípios de MG dentro do raio de Divinópolis."""
import csv
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

from pydantic import BaseModel

CSV_PATH = Path(__file__).parent / "data" / "municipios_mg_raio.csv"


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


def carregar_municipios(path: str | Path = CSV_PATH) -> dict[str, Municipio]:
    with open(path, encoding="utf-8", newline="") as f:
        return {
            row["codigo_ibge"]: Municipio(
                codigo_ibge=row["codigo_ibge"],
                nome=row["nome"],
                lat=float(row["lat"]),
                lon=float(row["lon"]),
                dist_km=float(row["dist_km"]),
            )
            for row in csv.DictReader(f)
        }
