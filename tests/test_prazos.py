from datetime import date, datetime, timezone

from monitor.prazos import BRT, dias_restantes, proxima_quarta, proximo_resumo


def test_dias_restantes_meia_noite():
    agora = datetime(2026, 12, 15, 22, 0, tzinfo=BRT)
    assert dias_restantes(datetime(2026, 12, 16, 23, 59, tzinfo=BRT), agora) == 1
    # 17/12 02:30 UTC = 16/12 23:30 BRT
    assert dias_restantes(datetime(2026, 12, 17, 2, 30, tzinfo=timezone.utc), agora) == 1


def test_dias_restantes_agora_em_utc_cruza_dia():
    # 16/12 01:00 UTC = 15/12 22:00 BRT
    agora = datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc)
    assert dias_restantes(datetime(2026, 12, 15, 23, 59, tzinfo=BRT), agora) == 0


def test_dias_restantes_negativo():
    agora = datetime(2026, 12, 15, 10, 0, tzinfo=BRT)
    assert dias_restantes(datetime(2026, 12, 13, 9, 0, tzinfo=BRT), agora) == -2


def test_proximo_resumo():
    assert proximo_resumo(date(2026, 12, 15)) == date(2027, 1, 1)
    assert proximo_resumo(date(2026, 12, 3)) == date(2026, 12, 15)
    assert proximo_resumo(date(2026, 12, 1)) == date(2026, 12, 15)
    assert proximo_resumo(date(2026, 12, 31)) == date(2027, 1, 1)


def test_proxima_quarta():
    assert proxima_quarta(date(2026, 12, 16)) == date(2026, 12, 23)  # quarta -> próxima
    assert proxima_quarta(date(2026, 12, 15)) == date(2026, 12, 16)
    assert proxima_quarta(date(2026, 12, 17)) == date(2026, 12, 23)
