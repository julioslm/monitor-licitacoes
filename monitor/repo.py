"""Acesso ao banco: protocolo Repo, FakeRepo (testes) e SupabaseRepo."""
from datetime import datetime, timezone
from collections.abc import Callable
from typing import Any, Protocol

from monitor.modelos import Oportunidade

PAGINA = 1000  # limite de linhas por select do PostgREST/Supabase
STATUS_FECHADOS = {"Encerrado", "Descartado", "Descartado auto", "Ganho", "Perdido"}

# Campos que vêm da fonte (PNCP) e são sempre atualizados no upsert.
CAMPOS_FONTE = [
    "cnpj", "ano", "sequencial", "orgao", "municipio_ibge", "municipio_nome",
    "modalidade", "objeto", "valor_estimado", "data_publicacao", "data_abertura",
    "data_encerramento", "situacao", "link_origem", "fonte",
    "municipio_exibicao", "dist_km", "regional",
]
# Análise (IA/região): só sobrescreve quando o novo valor não é nulo/vazio.
CAMPOS_ANALISE = [
    "categorias", "relevancia", "resumo_ia", "aderencia_pct", "aderencia_faixa",
]
# Campos do dono / de controle: nunca tocados pelo upsert.
CAMPOS_PROTEGIDOS = ["status", "anotacoes", "alertado_em", "criado_em"]


def _vazio(v: Any) -> bool:
    return v is None or v == [] or v == {}


def campos_para_atualizar(novo: Oportunidade) -> dict[str, Any]:
    """Colunas a gravar numa linha já existente (regra de não sobrescrever)."""
    d = novo.model_dump()
    out = {k: d[k] for k in CAMPOS_FONTE}
    out.update({k: d[k] for k in CAMPOS_ANALISE if not _vazio(d[k])})
    return out


def _agora() -> datetime:
    return datetime.now(timezone.utc)


class Repo(Protocol):
    def upsert(self, o: Oportunidade) -> bool: ...
    def abertas(self) -> list[Oportunidade]: ...
    def atualizar(self, id_controle: str, **campos) -> None: ...
    def marcar_alertado(self, ids: list[str]) -> None: ...
    def registrar_execucao(self, tipo: str, inicio: datetime, fim: datetime,
                           encontrados: int = 0, novos: int = 0,
                           erros: list | None = None) -> None: ...
    def ultimo_envio(self, tipo: str) -> datetime | None: ...
    def registrar_envio(self, tipo: str, qtd: int) -> None: ...
    def todas(self) -> list[Oportunidade]: ...
    def listar_push(self) -> list[dict]: ...
    def remover_push(self, endpoint: str) -> None: ...
    def ler_raio(self) -> float | None: ...


class _PushFake:
    raio: float | None = None

    def ler_raio(self) -> float | None:
        return self.raio

    def listar_push(self) -> list[dict]:
        return list(self.push)

    def remover_push(self, endpoint: str) -> None:
        self.push = [p for p in self.push if p["endpoint"] != endpoint]


class FakeRepo(_PushFake):
    def __init__(self) -> None:
        self._dados: dict[str, Oportunidade] = {}
        self.execucoes: list[dict] = []
        self.envios: list[dict] = []
        self.push: list[dict] = []

    def upsert(self, o: Oportunidade) -> bool:
        atual = self._dados.get(o.id_controle)
        agora = _agora()
        if atual is None:
            self._dados[o.id_controle] = o.model_copy(
                update={"criado_em": agora, "atualizado_em": agora}
            )
            return True
        self._dados[o.id_controle] = atual.model_copy(
            update={**campos_para_atualizar(o), "atualizado_em": agora}
        )
        return False

    def todas(self) -> list[Oportunidade]:
        return list(self._dados.values())

    def abertas(self) -> list[Oportunidade]:
        return [o for o in self._dados.values() if o.status not in STATUS_FECHADOS]

    def atualizar(self, id_controle: str, **campos) -> None:
        atual = self._dados[id_controle]  # KeyError se não existir
        self._dados[id_controle] = atual.model_copy(
            update={**campos, "atualizado_em": _agora()}
        )

    def marcar_alertado(self, ids: list[str]) -> None:
        agora = _agora()
        for i in ids:
            self.atualizar(i, alertado_em=agora)

    def registrar_execucao(self, tipo, inicio, fim, encontrados=0, novos=0, erros=None):
        self.execucoes.append(dict(tipo=tipo, inicio=inicio, fim=fim,
                                   encontrados=encontrados, novos=novos,
                                   erros=erros or []))

    def ultimo_envio(self, tipo: str) -> datetime | None:
        ts = [e["enviado_em"] for e in self.envios if e["tipo"] == tipo]
        return max(ts) if ts else None

    def registrar_envio(self, tipo: str, qtd: int) -> None:
        self.envios.append(dict(tipo=tipo, enviado_em=_agora(), qtd=qtd))


def _serializa(d: dict) -> dict:
    """datetime -> ISO para o JSON do PostgREST."""
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items()}


class SupabaseRepo:
    """Implementação sobre supabase-py (chave de serviço; ignora RLS)."""

    def __init__(self, url: str, service_key: str) -> None:
        self._url, self._key = url, service_key
        self._cli = None  # criado sob demanda (sem rede na construção)

    @property
    def cli(self):
        if self._cli is None:
            from supabase import create_client

            self._cli = create_client(self._url, self._key)
        return self._cli

    def upsert(self, o: Oportunidade) -> bool:
        t = self.cli.table("oportunidades")
        existe = t.select("id_controle").eq("id_controle", o.id_controle).execute().data
        if not existe:
            row = o.model_dump(exclude={"criado_em", "atualizado_em"})
            t.insert(_serializa(row)).execute()
            return True
        t.update(_serializa(campos_para_atualizar(o))).eq(
            "id_controle", o.id_controle
        ).execute()
        return False

    def _ler(self, consulta: Callable[[], Any]) -> list[Oportunidade]:
        """Lê todas as linhas em páginas (PostgREST limita cada select a 1000).

        `consulta()` devolve um select novo a cada página; a ordem por
        id_controle mantém a paginação estável.
        """
        out: list[Oportunidade] = []
        inicio = 0
        while True:
            dados = (consulta().order("id_controle")
                     .range(inicio, inicio + PAGINA - 1).execute().data)
            out.extend(Oportunidade(**r) for r in dados)
            if len(dados) < PAGINA:
                return out
            inicio += PAGINA

    def todas(self) -> list[Oportunidade]:
        return self._ler(lambda: self.cli.table("oportunidades").select("*"))

    def abertas(self) -> list[Oportunidade]:
        return self._ler(lambda: self.cli.table("oportunidades").select("*")
                         .not_.in_("status", sorted(STATUS_FECHADOS)))

    def atualizar(self, id_controle: str, **campos) -> None:
        r = (self.cli.table("oportunidades").update(_serializa(campos))
             .eq("id_controle", id_controle).execute())
        if not r.data:
            raise KeyError(id_controle)

    def marcar_alertado(self, ids: list[str]) -> None:
        if ids:
            (self.cli.table("oportunidades")
             .update({"alertado_em": _agora().isoformat()})
             .in_("id_controle", ids).execute())

    def registrar_execucao(self, tipo, inicio, fim, encontrados=0, novos=0, erros=None):
        self.cli.table("execucoes").insert(_serializa(dict(
            tipo=tipo, inicio=inicio, fim=fim, encontrados=encontrados,
            novos=novos, erros=erros or []))).execute()

    def ultimo_envio(self, tipo: str) -> datetime | None:
        r = (self.cli.table("envios").select("enviado_em").eq("tipo", tipo)
             .order("enviado_em", desc=True).limit(1).execute().data)
        return datetime.fromisoformat(r[0]["enviado_em"]) if r else None

    def registrar_envio(self, tipo: str, qtd: int) -> None:
        self.cli.table("envios").insert({"tipo": tipo, "qtd": qtd}).execute()

    def listar_push(self) -> list[dict]:
        return self.cli.table("push_inscricoes").select("endpoint,p256dh,auth").execute().data

    def remover_push(self, endpoint: str) -> None:
        self.cli.table("push_inscricoes").delete().eq("endpoint", endpoint).execute()

    def ler_raio(self) -> float | None:
        """Raio definido no painel (tabela `configuracao`); None se não houver."""
        linhas = (self.cli.table("configuracao").select("valor")
                  .eq("chave", "raio_km").execute().data)
        return float(linhas[0]["valor"]) if linhas else None
