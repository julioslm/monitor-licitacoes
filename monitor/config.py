"""Carrega config.yaml e perfil_labplan.yaml."""
from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class Centro(BaseModel):
    nome: str
    codigo_ibge: str
    lat: float
    lon: float


class PncpConfig(BaseModel):
    modalidades: list[int] = Field(default_factory=list)


class CopasaConfig(BaseModel):
    ativo: bool = False
    url: str = ""
    seletores: dict[str, str] = Field(default_factory=lambda: {
        "item": "tr.licitacao", "numero": "td.numero", "objeto": "td.objeto",
        "data": "td.data", "link": "a"})


class Config(BaseModel):
    uf: str
    centro: Centro
    raio_km: float
    excluir_municipios: list[str] = Field(default_factory=list)
    palavras: dict[str, list[str]]
    exclusoes: list[str] = Field(default_factory=list)
    pncp: PncpConfig = Field(default_factory=PncpConfig)
    copasa: CopasaConfig = Field(default_factory=CopasaConfig)
    perfil_laboratorio: str
    ia_modelo: str
    ia_max_chars: int = 60000


class PerfilLabPlan(BaseModel):
    servicos: list[str] = Field(default_factory=list)
    acreditacoes: list[str] = Field(default_factory=list)
    parametros_acreditados: list[str] = Field(default_factory=list)
    registros: list[str] = Field(default_factory=list)
    equipamentos: list[str] = Field(default_factory=list)
    observacoes: str = ""


def _ler(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def carregar_config(path: str | Path = "config.yaml") -> Config:
    return Config(**_ler(path))


def carregar_perfil(path: str | Path = "perfil_labplan.yaml") -> PerfilLabPlan:
    return PerfilLabPlan(**_ler(path))
