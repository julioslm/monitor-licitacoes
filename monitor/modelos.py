"""Modelos de dados compartilhados."""
from datetime import datetime

from pydantic import BaseModel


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
