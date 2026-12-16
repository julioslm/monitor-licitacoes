"""Gera monitor/data/municipios_mg.csv: todos os municípios de MG com a distância ao centro.

O raio é aplicado na hora da coleta (config.yaml ou o valor definido no painel).

Uso: python scripts/gerar_municipios.py
"""
import csv
import io
import sys
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from monitor.config import carregar_config  # noqa: E402
from monitor.municipios import CSV_PATH, haversine_km  # noqa: E402

URL = "https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv"
CODIGO_UF_MG = "31"


def main() -> None:
    cfg = carregar_config(RAIZ / "config.yaml")
    texto = httpx.get(URL, timeout=60, follow_redirects=True).raise_for_status().text
    excluidos = {n.casefold() for n in cfg.excluir_municipios}
    linhas = []
    for row in csv.DictReader(io.StringIO(texto)):
        if row["codigo_uf"] != CODIGO_UF_MG:
            continue
        if row["nome"].casefold() in excluidos:
            continue
        lat, lon = float(row["latitude"]), float(row["longitude"])
        dist = haversine_km(cfg.centro.lat, cfg.centro.lon, lat, lon)
        if row["codigo_ibge"] == cfg.centro.codigo_ibge:
            dist = 0.0  # sede: distância zero por definição
        linhas.append((row["codigo_ibge"], row["nome"], lat, lon, round(dist, 1)))
    linhas.sort(key=lambda r: r[4])
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codigo_ibge", "nome", "lat", "lon", "dist_km"])
        w.writerows(linhas)
    print(f"{len(linhas)} municípios gravados em {CSV_PATH}")


if __name__ == "__main__":
    main()
