"""Cálculos de prazo, sempre no fuso America/Sao_Paulo."""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

BRT = ZoneInfo("America/Sao_Paulo")


def dias_restantes(encerramento: datetime, agora: datetime) -> int:
    """Diferença de datas de calendário em BRT (negativa se já passou)."""
    return (encerramento.astimezone(BRT).date() - agora.astimezone(BRT).date()).days


def proximo_resumo(d: date) -> date:
    """Próximo dia 1 ou 15, estritamente depois de `d`."""
    if d.day < 15:
        return d.replace(day=15)
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1)


def proxima_quarta(d: date) -> date:
    """Próxima quarta-feira, estritamente depois de `d`."""
    return d + timedelta(days=(2 - d.weekday()) % 7 or 7)
