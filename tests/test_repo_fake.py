from datetime import datetime, timedelta, timezone

import pytest

from monitor.modelos import Oportunidade
from monitor.repo import FakeRepo


@pytest.fixture(params=["fake"])
def repo(request):
    # Contrato único; SupabaseRepo pode entrar aqui depois.
    return FakeRepo()


def op(id_="1", **kw):
    base = dict(id_controle=id_, cnpj="1", ano=2026, sequencial=1, objeto="obj")
    base.update(kw)
    return Oportunidade(**base)


def get(repo, id_):
    return next(o for o in repo.todas() if o.id_controle == id_)


def test_upsert_novo_e_repetido(repo):
    assert repo.upsert(op()) is True
    assert repo.upsert(op()) is False


def test_upsert_nao_sobrescreve_campos_do_dono(repo):
    repo.upsert(op())
    repo.atualizar("1", status="Interesse", anotacoes="ligar segunda")
    repo.upsert(op(situacao="Suspensa", objeto="novo objeto", valor_estimado=10.0))
    o = get(repo, "1")
    assert (o.status, o.anotacoes) == ("Interesse", "ligar segunda")
    assert (o.situacao, o.objeto, o.valor_estimado) == ("Suspensa", "novo objeto", 10.0)


def test_upsert_atualiza_datas_fonte(repo):
    repo.upsert(op())
    nova = datetime(2027, 1, 5, tzinfo=timezone.utc)
    repo.upsert(op(data_encerramento=nova))
    assert get(repo, "1").data_encerramento == nova


def test_upsert_sem_ia_nao_apaga_analise(repo):
    repo.upsert(op(relevancia=8, resumo_ia={"a": 1}, aderencia_pct=90,
                   aderencia_faixa="Alta", categorias=["agua"]))
    repo.upsert(op())  # checagem rápida, sem IA
    o = get(repo, "1")
    assert o.relevancia == 8 and o.resumo_ia == {"a": 1}
    assert (o.aderencia_pct, o.aderencia_faixa) == (90, "Alta")
    assert o.categorias == ["agua"]


def test_upsert_com_ia_posterior_preenche(repo):
    repo.upsert(op())
    repo.upsert(op(relevancia=7, aderencia_pct=60, aderencia_faixa="Média"))
    assert get(repo, "1").relevancia == 7


def test_upsert_preserva_alertado_em(repo):
    repo.upsert(op())
    repo.marcar_alertado(["1"])
    repo.upsert(op())
    assert get(repo, "1").alertado_em is not None


def test_abertas_exclui_encerrado_e_descartado(repo):
    for i, st in enumerate(["Novo", "Interesse", "Proposta enviada", "Encerrado",
                            "Descartado", "Descartado auto", "Ganho", "Perdido"]):
        repo.upsert(op(str(i)))
        repo.atualizar(str(i), status=st)
    assert {o.status for o in repo.abertas()} == {"Novo", "Interesse", "Proposta enviada"}


def test_atualizar_status_automatico(repo):
    repo.upsert(op())
    repo.atualizar("1", status="Encerrado")
    assert repo.abertas() == []


def test_atualizar_inexistente_levanta(repo):
    with pytest.raises(KeyError):
        repo.atualizar("x", status="Encerrado")


def test_marcar_alertado(repo):
    repo.upsert(op("1"))
    repo.upsert(op("2"))
    repo.marcar_alertado(["1"])
    assert get(repo, "1").alertado_em is not None
    assert get(repo, "2").alertado_em is None


def test_envios(repo):
    assert repo.ultimo_envio("resumo") is None
    repo.registrar_envio("resumo", 3)
    repo.registrar_envio("alerta", 1)
    u = repo.ultimo_envio("resumo")
    assert datetime.now(timezone.utc) - u < timedelta(seconds=5)
    assert repo.ultimo_envio("alerta") is not None


def test_registrar_execucao(repo):
    t = datetime.now(timezone.utc)
    repo.registrar_execucao("varredura", t, t, encontrados=5, novos=2, erros=["x"])
    assert repo.execucoes[0]["novos"] == 2
