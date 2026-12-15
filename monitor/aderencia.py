"""Cálculo da aderência LabPlan (spec §7.9) – feito em código, não pela IA."""
import math
from typing import Literal

from pydantic import BaseModel

from monitor.modelos import ItemAderencia


class Aderencia(BaseModel):
    percentual: int | None
    faixa: Literal["Alta", "Média", "Baixa", "Sem dados"]


def calcular_aderencia(itens: list[ItemAderencia]) -> Aderencia:
    avaliaveis = [i for i in itens if i.status != "verificar"]
    if not avaliaveis:
        return Aderencia(percentual=None, faixa="Sem dados")
    pontos = sum(1.0 if i.status == "atende" else 0.5 if i.status == "parcial" else 0.0
                 for i in avaliaveis)
    pct = math.floor(pontos / len(avaliaveis) * 100 + 0.5)
    faixa = "Alta" if pct >= 80 else "Média" if pct >= 50 else "Baixa"
    return Aderencia(percentual=pct, faixa=faixa)
