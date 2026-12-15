"""Modelos de dados compartilhados."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class Contratacao(BaseModel):
    id_controle: str
    cnpj: str
    ano: int
    sequencial: int
    orgao: str | None = None
    municipio_ibge: str | None = None
    municipio_nome: str | None = None
    modalidade: str | None = None
    objeto: str | None = None
    valor_estimado: float | None = None
    data_publicacao: datetime | None = None
    data_abertura: datetime | None = None
    data_encerramento: datetime | None = None  # tz America/Sao_Paulo
    situacao: str | None = None
    link_origem: str | None = None
    fonte: str = "PNCP"


class Arquivo(BaseModel):
    nome: str
    url: str
    tipo: str | None = None


class TextoEdital(BaseModel):
    texto: str
    fonte: Literal["pdf", "ocr", "objeto"]


class ItemAderencia(BaseModel):
    exigencia: str
    tipo: Literal["servico", "habilitacao", "acreditacao", "registro", "equipamento", "outro"]
    status: Literal["atende", "parcial", "nao_atende", "verificar"]
    nota: str = ""


class ResumoIA(BaseModel):
    categorias: list[Literal["agua", "licenciamento", "ambiental"]] = Field(default_factory=list)
    relevancia: int = Field(ge=0, le=10)
    objeto_resumido: str
    valor_estimado: float | None = None
    data_encerramento: datetime | None = None
    vigencia: str | None = None
    servicos: list[str] = Field(default_factory=list)
    habilitacao_tecnica: list[str] = Field(default_factory=list)
    documentos: list[str] = Field(default_factory=list)
    plataforma: str | None = None
    motivo: str
    fonte_texto: Literal["pdf", "ocr", "objeto"]
    exigencias: list[ItemAderencia] = Field(default_factory=list)


class Oportunidade(Contratacao):
    """Linha da tabela `oportunidades` (mapeamento 1:1 com as colunas)."""

    municipio_exibicao: str | None = None
    dist_km: float | None = None
    regional: bool = False
    categorias: list[str] = Field(default_factory=list)
    relevancia: int | None = None
    resumo_ia: dict | None = None
    aderencia_pct: int | None = None
    aderencia_faixa: str | None = None
    status: str = "Novo"
    anotacoes: str = ""
    alertado_em: datetime | None = None
    criado_em: datetime | None = None
    atualizado_em: datetime | None = None
