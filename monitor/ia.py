"""Leitura do edital pelo Claude -> ResumoIA."""
import json
import logging
import re

from pydantic import ValidationError

from monitor.config import Config, PerfilLabPlan
from monitor.modelos import Contratacao, ResumoIA, TextoEdital

log = logging.getLogger(__name__)

MAX_TENTATIVAS = 2
MAX_TOKENS = 16000  # inclui o raciocínio (thinking) do modelo

_TEXTO_OU_NULO = {"type": ["string", "null"]}
_LISTA_TEXTO = {"type": "array", "items": {"type": "string"}}

# Saída estruturada: a API garante JSON válido neste formato (sem aspas quebradas).
ESQUEMA = {
    "type": "object",
    "properties": {
        "categorias": {"type": "array",
                       "items": {"type": "string", "enum": ["agua", "licenciamento", "ambiental"]}},
        "relevancia": {"type": "integer"},
        "objeto_resumido": {"type": "string"},
        "valor_estimado": {"type": ["number", "null"]},
        "data_encerramento": _TEXTO_OU_NULO,
        "vigencia": _TEXTO_OU_NULO,
        "servicos": _LISTA_TEXTO,
        "habilitacao_tecnica": _LISTA_TEXTO,
        "documentos": _LISTA_TEXTO,
        "plataforma": _TEXTO_OU_NULO,
        "motivo": {"type": "string"},
        "exigencias": {"type": "array", "items": {
            "type": "object",
            "properties": {
                "exigencia": {"type": "string"},
                "tipo": {"type": "string", "enum": ["servico", "habilitacao", "acreditacao",
                                                     "registro", "equipamento", "outro"]},
                "status": {"type": "string",
                           "enum": ["atende", "parcial", "nao_atende", "verificar"]},
                "nota": {"type": "string"},
            },
            "required": ["exigencia", "tipo", "status", "nota"],
            "additionalProperties": False,
        }},
    },
    "required": ["categorias", "relevancia", "objeto_resumido", "valor_estimado",
                 "data_encerramento", "vigencia", "servicos", "habilitacao_tecnica",
                 "documentos", "plataforma", "motivo", "exigencias"],
    "additionalProperties": False,
}

SISTEMA = (
    "Você é analista de licitações de um laboratório ambiental. "
    "Responda SOMENTE com um único objeto JSON válido, sem texto antes ou depois."
)

REGRAS_RELEVANCIA = """Regras de relevância (0 a 10):
- Monitoramento ambiental (efluentes, água, esgoto, qualidade do ar, ruído) = relevância ALTA (7 a 10).
- Licenciamento e áreas ambientais afins = relevância MÉDIA (4 a 6).
- Compra de água (fornecimento, galões) ou obra civil = relevância 0 a 2.
- As credenciais/acreditações do laboratório ainda não informadas não reduzem a nota de relevância."""

FORMATO_JSON = """Formato do JSON:
{
  "categorias": ["agua" | "licenciamento" | "ambiental", ...],
  "relevancia": inteiro 0-10,
  "objeto_resumido": "texto curto",
  "valor_estimado": número ou null,
  "data_encerramento": "ISO 8601" ou null,
  "vigencia": "texto" ou null,
  "servicos": ["..."],
  "habilitacao_tecnica": ["..."],
  "documentos": ["..."],
  "plataforma": "texto" ou null,
  "motivo": "justificativa curta da relevância",
  "exigencias": [
    {"exigencia": "...", "tipo": "servico|habilitacao|acreditacao|registro|equipamento|outro",
     "status": "atende|parcial|nao_atende|verificar", "nota": "nota curta"}
  ]
}
Não calcule percentual de aderência; apenas classifique cada exigência."""

REGRA_VERIFICAR = (
    "Compare cada exigência do edital (serviços/parâmetros, habilitação técnica, acreditações, "
    "registros, equipamentos, prazos, abrangência geográfica) com o perfil do LabPlan. "
    "Regra: marque 'verificar' quando o perfil não informa."
)


def _lista(itens: list[str]) -> str:
    return "; ".join(itens) if itens else "a informar"


def _perfil_texto(perfil: PerfilLabPlan) -> str:
    return (
        f"- Serviços: {_lista(perfil.servicos)}\n"
        f"- Acreditações: {_lista(perfil.acreditacoes)}\n"
        f"- Parâmetros acreditados: {_lista(perfil.parametros_acreditados)}\n"
        f"- Registros (CRQ/CREA): {_lista(perfil.registros)}\n"
        f"- Equipamentos: {_lista(perfil.equipamentos)}\n"
        f"- Observações: {perfil.observacoes or 'a informar'}"
    )


def _fmt(v) -> str:
    return "não informado" if v is None else str(v)


def montar_prompt(c: Contratacao, texto: TextoEdital, cfg: Config, perfil: PerfilLabPlan) -> str:
    meta = (
        f"Órgão: {_fmt(c.orgao)}\n"
        f"Município: {_fmt(c.municipio_nome)}\n"
        f"Modalidade: {_fmt(c.modalidade)}\n"
        f"Objeto: {_fmt(c.objeto)}\n"
        f"Valor estimado: {_fmt(c.valor_estimado)}\n"
        f"Data de publicação: {_fmt(c.data_publicacao)}\n"
        f"Data de abertura das propostas: {_fmt(c.data_abertura)}\n"
        f"Data de encerramento das propostas: {_fmt(c.data_encerramento)}"
    )
    if texto.fonte == "objeto":
        corpo = ("Não há texto do edital legível; você recebeu apenas o objeto e os metadados "
                 "acima. Avalie com base neles e marque 'verificar' no que não der para saber.")
    else:
        corpo = "Texto do edital:\n" + texto.texto[: cfg.ia_max_chars]
    return (
        f"Perfil do laboratório:\n{cfg.perfil_laboratorio.strip()}\n\n"
        f"Perfil LabPlan (detalhado):\n{_perfil_texto(perfil)}\n\n"
        f"{REGRAS_RELEVANCIA}\n\n{REGRA_VERIFICAR}\n\n{FORMATO_JSON}\n\n"
        f"Contratação:\n{meta}\n\n{corpo}"
    )


def _extrair_json(txt: str) -> dict:
    m = re.search(r"\{.*\}", txt, re.DOTALL)
    if not m:
        raise ValueError("sem JSON")
    obj = json.loads(m.group(0))
    if not isinstance(obj, dict):
        raise ValueError("JSON não é objeto")
    return obj


def ler_edital(c: Contratacao, texto: TextoEdital, cfg: Config, cliente,
               perfil: PerfilLabPlan) -> ResumoIA | None:
    prompt = montar_prompt(c, texto, cfg, perfil)
    for tentativa in range(1, MAX_TENTATIVAS + 1):
        try:
            resp = cliente.messages.create(
                model=cfg.ia_modelo, max_tokens=MAX_TOKENS, system=SISTEMA,
                messages=[{"role": "user", "content": prompt}],
                output_config={"format": {"type": "json_schema", "schema": ESQUEMA}},
            )
            parada = getattr(resp, "stop_reason", None)
            if parada in ("max_tokens", "refusal"):
                raise ValueError(f"resposta interrompida ({parada})")
            saida = "".join(b.text for b in resp.content if getattr(b, "type", None) == "text")
            dados = _extrair_json(saida)
            dados["fonte_texto"] = texto.fonte  # definido pelo código
            return ResumoIA(**dados)
        except (ValueError, ValidationError, TypeError) as e:
            log.warning("resposta da IA inválida (tentativa %d): %s", tentativa, e)
        except Exception as e:  # noqa: BLE001 - erro de API nunca derruba o job
            log.warning("falha na chamada à IA (tentativa %d): %s", tentativa, e)
    return None


def criar_cliente():
    """Cliente Anthropic real; lê ANTHROPIC_API_KEY do ambiente."""
    import anthropic

    return anthropic.Anthropic()
