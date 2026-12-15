from monitor.aderencia import calcular_aderencia
from monitor.modelos import ItemAderencia


def _i(status):
    return ItemAderencia(exigencia="x", tipo="servico", status=status, nota="")


def test_aderencia_calculo():
    r = calcular_aderencia([_i("atende"), _i("atende"), _i("parcial"), _i("nao_atende"), _i("verificar")])
    assert r.percentual == 63 and r.faixa == "Média"


def test_aderencia_limites():
    assert calcular_aderencia([_i("atende")] * 4 + [_i("nao_atende")]).faixa == "Alta"  # 80
    r79 = calcular_aderencia([_i("atende")] * 79 + [_i("nao_atende")] * 21)
    assert (r79.percentual, r79.faixa) == (79, "Média")
    r49 = calcular_aderencia([_i("atende")] * 49 + [_i("nao_atende")] * 51)
    assert (r49.percentual, r49.faixa) == (49, "Baixa")
    r50 = calcular_aderencia([_i("atende"), _i("nao_atende")])
    assert (r50.percentual, r50.faixa) == (50, "Média")


def test_aderencia_sem_itens_sem_dados():
    for itens in ([], [_i("verificar"), _i("verificar")]):
        r = calcular_aderencia(itens)
        assert r.percentual is None and r.faixa == "Sem dados"
