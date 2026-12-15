"""SupabaseRepo com cliente falso (sem rede): paginação e filtros."""
from types import SimpleNamespace

from monitor.repo import STATUS_FECHADOS, SupabaseRepo


def linha(i):
    return dict(id_controle=f"{i:06d}", cnpj="1", ano=2026, sequencial=i, objeto="obj")


class QueryFake:
    """Query builder do PostgREST: registra as chamadas e devolve fatias de `linhas`."""

    def __init__(self, linhas, log):
        self.linhas, self.log = linhas, log
        self._range = None

    def select(self, *a):
        self.log.append(("select", a))
        return self

    def order(self, col, desc=False):
        self.log.append(("order", col))
        return self

    @property
    def not_(self):
        self.log.append(("not",))
        return self

    def in_(self, col, valores):
        self.log.append(("in_", col, tuple(valores)))
        return self

    def range(self, ini, fim):
        self.log.append(("range", ini, fim))
        self._range = (ini, fim)
        return self

    def execute(self):
        ini, fim = self._range if self._range else (0, 999)
        fim = min(fim, ini + 999)  # PostgREST corta em 1000 linhas
        return SimpleNamespace(data=self.linhas[ini:fim + 1])


class CliFake:
    def __init__(self, linhas):
        self.linhas, self.log = linhas, []

    def table(self, nome):
        self.log.append(("table", nome))
        return QueryFake(self.linhas, self.log)


def repo_com(linhas):
    r = SupabaseRepo("http://x", "k")
    r._cli = CliFake(linhas)
    return r


def ranges(r):
    return [e[1:] for e in r._cli.log if e[0] == "range"]


def test_todas_pagina_ate_pagina_curta():
    r = repo_com([linha(i) for i in range(1003)])
    ops = r.todas()
    assert len(ops) == 1003
    assert ranges(r) == [(0, 999), (1000, 1999)]
    assert ("order", "id_controle") in r._cli.log


def test_abertas_pagina_e_filtra_status():
    r = repo_com([linha(i) for i in range(1003)])
    assert len(r.abertas()) == 1003
    assert ranges(r) == [(0, 999), (1000, 1999)]
    assert ("in_", "status", tuple(sorted(STATUS_FECHADOS))) in r._cli.log


def test_pagina_exata_de_1000_faz_consulta_extra_vazia():
    r = repo_com([linha(i) for i in range(1000)])
    assert len(r.todas()) == 1000
    assert ranges(r) == [(0, 999), (1000, 1999)]


def test_vazio():
    r = repo_com([])
    assert r.todas() == [] and ranges(r) == [(0, 999)]
