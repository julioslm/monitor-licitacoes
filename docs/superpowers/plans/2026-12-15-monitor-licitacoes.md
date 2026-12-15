# Monitor de Licitações – Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Coletor automático de licitações de monitoramento ambiental (água, efluentes, esgoto, ar, ruído, licenciamento) em MG num raio de 200 km de Divinópolis, com leitura do edital por IA, painel web e e-mails.

**Architecture:** Pacote Python `monitor/` executado por GitHub Actions em três jobs (checagem rápida diária, varredura completa às quartas, resumo nos dias 1 e 15). Dados no Supabase (Postgres + login). Painel React/Vite estático lendo o Supabase com RLS.

**Tech Stack:** Python 3.12, httpx, pydantic v2, pypdf, pytesseract (fallback OCR), anthropic SDK, supabase-py, jinja2, pytest + respx; Supabase; React 18 + Vite + TypeScript + supabase-js + vitest; GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-14-monitor-licitacoes-design.md`

## Global Constraints

- Somente UF **MG**; centro **Divinópolis** (IBGE 3122306, lat -20.1446, lon -44.8912); raio **200 km** haversine; raio e exclusões em `config.yaml`.
- Fuso **America/Sao_Paulo** para todas as datas exibidas e cálculos de prazo; crons em UTC.
- Prazo = **data de encerramento das propostas** (`dataEncerramentoProposta`).
- Categorias: `agua`, `licenciamento`, `ambiental` (lista de termos no spec §2.3 e §7.3).
- Aderência LabPlan (spec §7.9): % = (atende + 0,5·parcial)/(total − verificar); Alta ≥ 80, Média 50–79, Baixa < 50; sem itens avaliáveis → "Sem dados"; calculado em código.
- Relevância < 4 → status `Descartado auto` (fora dos e-mails, visível por filtro).
- Status: `Novo`, `Interesse`, `Proposta enviada`, `Ganho`, `Perdido`, `Descartado`, `Descartado auto`, `Encerrado`.
- Nenhum segredo no repositório: `ANTHROPIC_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `RESEND_API_KEY`, `EMAIL_DESTINO`, `PAINEL_URL` vêm de env/secrets.
- Requisições às fontes: user-agent genérico (`monitor-licitacoes/1.0`), pausa ≥ 0,5 s entre chamadas, 3 tentativas com backoff.
- Custo: hospedagem R$ 0; IA só nos editais que passam no filtro de palavras-chave.

## Review Focus

1. **Resposta inesperada do PNCP** (página vazia, HTTP 204, campo ausente, 5xx persistente) → o job não quebra; registra erro em `execucoes` e segue com o que conseguiu. (Teste na Task 3.)
2. **Edital sem PDF legível** (escaneado, ZIP com vários arquivos, só link externo) → oportunidade é salva e resumida pelo objeto, `resumo_ia.fonte_texto = "objeto"`. (Teste na Task 5/6.)
3. **Mesmo edital visto pela checagem diária e depois pela varredura** → um único registro e **no máximo um** alerta (`alertado_em`). (Teste na Task 8.)
4. **Edital adiado, suspenso ou revogado** depois de salvo → datas/situação atualizadas; prazo vencido vira `Encerrado`; nunca aparece como aberto. (Teste na Task 8.)
5. **Prazo perto da meia-noite / fuso** (encerramento 23:59 BRT = dia seguinte em UTC) → "dias restantes" calculado em BRT. (Teste na Task 4.)

---

## Estrutura de arquivos

```
config.yaml                      # raio, centro, palavras-chave, exclusões, perfil do laboratório
pyproject.toml
monitor/
  config.py                      # carrega config.yaml + env
  modelos.py                     # Contratacao, ResumoIA, Oportunidade (pydantic)
  municipios.py                  # haversine + lista de municípios no raio
  data/municipios_mg_raio.csv    # gerado (codigo_ibge,nome,lat,lon,dist_km)
  prazos.py                      # dias restantes, próximo resumo, próxima quarta
  pncp.py                        # cliente da API de consulta do PNCP
  regiao.py                      # decide se a contratação está na região
  triagem.py                     # filtro por palavras-chave e categorias
  edital.py                      # baixa arquivos e extrai texto
  ia.py                          # leitura do edital pelo Claude -> ResumoIA
  repo.py                        # acesso ao Supabase (Repo) + FakeRepo p/ testes
  emailer.py                     # monta e envia resumo/alerta
  templates/resumo.html.j2, alerta.html.j2
  copasa.py                      # leitor do portal da COPASA (isolado)
  jobs.py                        # CLI: checagem | varredura | resumo
supabase/migrations/001_init.sql
.github/workflows/checagem.yml, varredura.yml, resumo.yml
painel/                          # Vite + React + TS
  src/lib/supabase.ts, src/lib/filtros.ts, src/App.tsx, src/components/*
tests/ (pytest) · painel/src/**/*.test.ts (vitest)
README.md                        # passo a passo de contas e secrets
```

---

### Task 1: Base do projeto, configuração e municípios no raio

**Files:**
- Create: `pyproject.toml`, `config.yaml`, `perfil_labplan.yaml`, `monitor/__init__.py`, `monitor/config.py`, `monitor/municipios.py`, `scripts/gerar_municipios.py`, `monitor/data/municipios_mg_raio.csv`
- Test: `tests/test_municipios.py`

**Interfaces:**
- Produces: `haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float`; `carregar_municipios() -> dict[str, Municipio]` (chave = código IBGE 7 dígitos; `Municipio(codigo_ibge, nome, lat, lon, dist_km)`); `Config` (pydantic) via `carregar_config(path="config.yaml") -> Config` com campos `centro`, `raio_km`, `uf`, `excluir_municipios: list[str]`, `palavras: dict[str, list[str]]`, `exclusoes: list[str]`, `perfil_laboratorio: str`, `ia_modelo: str`; `carregar_perfil(path="perfil_labplan.yaml") -> PerfilLabPlan` (`servicos: list[str]`, `acreditacoes: list[str]`, `parametros_acreditados: list[str]`, `registros: list[str]`, `equipamentos: list[str]`, `observacoes: str`; listas vazias = "a informar").

- [ ] **Step 1: Testes**

```python
def test_divinopolis_distancia_zero():
    m = carregar_municipios()
    assert m["3122306"].dist_km == 0

def test_cidades_foco_estao_no_raio():
    nomes = {x.nome for x in carregar_municipios().values()}
    assert {"Oliveira", "Bambuí", "São Tiago", "Itaúna", "Formiga"} <= nomes

def test_fora_do_raio_e_fora_de_mg():
    nomes = {x.nome for x in carregar_municipios().values()}
    assert "Uberlândia" not in nomes and "Montes Claros" not in nomes

def test_haversine_conhecido():
    assert 55 < haversine_km(-20.1446, -44.8912, -20.6967, -44.8290) < 70  # Oliveira
```

- [ ] **Step 2:** `pytest tests/test_municipios.py -v` → FAIL (módulo inexistente).
- [ ] **Step 3:** `scripts/gerar_municipios.py` baixa `https://raw.githubusercontent.com/kelvins/municipios-brasileiros/main/csv/municipios.csv`, filtra `codigo_uf == 31`, calcula distância, mantém `≤ raio_km` e não listados em `excluir_municipios`, grava o CSV ordenado por distância. Rodar e commitar o CSV. `config.yaml` com centro/raio do Global Constraints, palavras-chave do spec §2.3/§7.3, exclusões ("água mineral", "garrafão", "galão", "caminhão-pipa", "hidrômetro", "rede de distribuição", "pavimentação", "aquisição de água") e `perfil_laboratorio` do spec §7.8.
- [ ] **Step 4:** testes → PASS.
- [ ] **Step 5:** commit `feat: config e municípios no raio de Divinópolis`.

### Task 2: Triagem por palavras-chave

**Files:** Create `monitor/triagem.py`; Test `tests/test_triagem.py`

**Interfaces:**
- Consumes: `Config.palavras`, `Config.exclusoes`.
- Produces: `classificar(texto: str, cfg: Config) -> set[str]` (categorias; vazio = irrelevante). Normaliza acentos e caixa (`unicodedata`), casa por palavra/frase inteira.

- [ ] **Step 1: Testes**

```python
@pytest.mark.parametrize("objeto,esperado", [
    ("Contratação de laboratório para análises de efluentes da ETE", {"agua"}),
    ("Serviços de análise de potabilidade conforme Portaria GM/MS 888/2021", {"agua"}),
    ("Monitoramento da qualidade do ar e ruído ambiental", {"ambiental"}),
    ("Elaboração de RCA/PCA para licenciamento ambiental (LAS) do aterro", {"licenciamento"}),
    ("Aquisição de água mineral em garrafão de 20 litros", set()),
    ("Locação de caminhão-pipa para abastecimento", set()),
    ("ANÁLISES DE ÁGUA BRUTA E TRATADA", {"agua"}),
])
def test_classificar(objeto, esperado, cfg):
    assert classificar(objeto, cfg) == esperado
```

- [ ] **Step 2:** FAIL. **Step 3:** implementar. **Step 4:** PASS. **Step 5:** commit `feat: triagem por palavras-chave`.

### Task 3: Cliente PNCP

**Files:** Create `monitor/modelos.py`, `monitor/pncp.py`, `tests/fixtures/pncp_proposta_p1.json`, `tests/fixtures/pncp_arquivos.json`; Test `tests/test_pncp.py`

**Interfaces:**
- Produces: `Contratacao` (pydantic): `id_controle` (= `numeroControlePNCP`), `cnpj`, `ano`, `sequencial`, `orgao`, `municipio_ibge`, `municipio_nome`, `modalidade`, `objeto`, `valor_estimado: float|None`, `data_publicacao`, `data_abertura: datetime|None`, `data_encerramento: datetime|None` (tz America/Sao_Paulo), `situacao`, `link_origem`, `fonte="PNCP"`.
- `class PNCP: listar_abertas(uf: str, data_final: date) -> Iterator[Contratacao]` (pagina todas as modalidades configuradas em `config.yaml` → `pncp.modalidades`); `buscar(id_controle: str) -> Contratacao|None`; `listar_arquivos(c: Contratacao) -> list[Arquivo(nome, url, tipo)]`; erros persistentes levantam `FonteIndisponivel`.

- [ ] **Step 0:** Confirmar no Swagger (`https://pncp.gov.br/api/consulta/swagger-ui/index.html`) endpoints, parâmetros obrigatórios e códigos de modalidade; gravar as fixtures com respostas reais (rodar de máquina/Actions com acesso; a sessão de desenvolvimento pode não alcançar pncp.gov.br — se não alcançar, montar fixture pelo schema do Swagger e marcar `# TODO validar em produção` no README).
- [ ] **Step 1: Testes** (respx): `test_paginacao_le_todas_as_paginas` (2 páginas → N itens); `test_converte_campos` (id_controle, datas com tz BRT, valor float); `test_pagina_vazia_204_encerra_sem_erro`; `test_5xx_tres_vezes_levanta_FonteIndisponivel`; `test_campo_ausente_vira_None`.
- [ ] **Step 2–4:** FAIL → implementar com httpx (timeout 30 s, retry/backoff, pausa 0,5 s) → PASS.
- [ ] **Step 5:** commit `feat: cliente PNCP`.

### Task 4: Região e prazos

**Files:** Create `monitor/regiao.py`, `monitor/prazos.py`; Test `tests/test_regiao.py`, `tests/test_prazos.py`

**Interfaces:**
- `na_regiao(c: Contratacao, texto_extra: str, municipios: dict[str, Municipio]) -> Localizacao|None`, `Localizacao(municipio_nome, dist_km: float|None, regional: bool)`. Regra: órgão em município do raio → `regional=False`; senão, se `objeto`/`texto_extra` cita nome de município do raio (palavra inteira, normalizado) → `regional=True` com a menor distância citada; senão `None`.
- `dias_restantes(encerramento: datetime, agora: datetime) -> int` (diferença de datas em BRT); `proximo_resumo(d: date) -> date` (próximo dia 1 ou 15, estritamente depois de `d`); `proxima_quarta(d: date) -> date` (estritamente depois).

- [ ] **Step 1: Testes**

```python
def test_orgao_no_raio(): ...  # município 3146107 (Oliveira) -> regional False, 55<dist<70
def test_orgao_fora_do_raio_cita_cidade(): ...  # órgão em Juiz de Fora (fora do raio) + objeto "em São Tiago/MG" -> regional True
def test_fora_da_regiao(): ...  # Uberlândia sem citação -> None
def test_dias_restantes_meia_noite():
    agora = datetime(2026,12,15,22,0,tzinfo=BRT)
    assert dias_restantes(datetime(2026,12,16,23,59,tzinfo=BRT), agora) == 1
    assert dias_restantes(datetime(2026,12,17,2,30,tzinfo=timezone.utc), agora) == 1  # 16/12 23:30 BRT
def test_proximo_resumo():
    assert proximo_resumo(date(2026,12,15)) == date(2027,1,1)
    assert proximo_resumo(date(2026,12,3)) == date(2026,12,15)
def test_proxima_quarta():
    assert proxima_quarta(date(2026,12,16)) == date(2026,12,23)
```

- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat: região e prazos`.

### Task 5: Download e extração de texto do edital

**Files:** Create `monitor/edital.py`; Test `tests/test_edital.py`, fixtures `tests/fixtures/edital_texto.pdf`, `edital_escaneado.pdf` (imagem), `edital.zip`

**Interfaces:**
- `extrair_texto(arquivos: list[Arquivo], baixar: Callable[[str], bytes]) -> TextoEdital(texto: str, fonte: Literal["pdf","ocr","objeto"])`. Prioriza arquivo cujo nome contém "edital"/"termo de referência"; abre ZIP e lê PDFs internos; usa OCR (pytesseract, `por`) só se o texto do PDF tiver < 200 caracteres; corta em `config.ia_max_chars` (padrão 60 000); sem nada legível → `texto=""`, `fonte="objeto"`.

- [ ] **Step 1: Testes:** `test_pdf_texto`, `test_zip_com_varios_pdfs_prioriza_edital`, `test_pdf_escaneado_usa_ocr` (marcar `@pytest.mark.skipif(not shutil.which("tesseract"))`), `test_sem_arquivos_fonte_objeto`, `test_corta_no_limite`.
- [ ] **Step 2–4:** FAIL → implementar (pypdf, zipfile, pdf2image+pytesseract) → PASS. **Step 5:** commit `feat: extração de texto do edital`.

### Task 6: Leitura do edital pela IA

**Files:** Create `monitor/ia.py`, `monitor/aderencia.py`; Modify `monitor/modelos.py`; Test `tests/test_ia.py`, `tests/test_aderencia.py`

**Interfaces:**
- `ResumoIA` (pydantic): `categorias: list[Literal["agua","licenciamento","ambiental"]]`, `relevancia: int (0–10)`, `objeto_resumido`, `valor_estimado: float|None`, `data_encerramento: datetime|None`, `vigencia: str|None`, `servicos: list[str]`, `habilitacao_tecnica: list[str]`, `documentos: list[str]`, `plataforma: str|None`, `motivo: str`, `fonte_texto: Literal["pdf","ocr","objeto"]`, `exigencias: list[ItemAderencia]` com `ItemAderencia(exigencia: str, tipo: Literal["servico","habilitacao","acreditacao","registro","equipamento","outro"], status: Literal["atende","parcial","nao_atende","verificar"], nota: str)`.
- `calcular_aderencia(itens: list[ItemAderencia]) -> Aderencia(percentual: int|None, faixa: Literal["Alta","Média","Baixa","Sem dados"])` em `monitor/aderencia.py`. O prompt recebe o `PerfilLabPlan` e manda marcar `verificar` quando o perfil não informa.
- `ler_edital(c: Contratacao, texto: TextoEdital, cfg: Config, cliente) -> ResumoIA|None`. `cliente` é injetável (fake nos testes). Prompt inclui `cfg.perfil_laboratorio` e as regras: monitoramento (efluentes, água, esgoto, ar, ruído) = alta relevância; licenciamento/afins = média; compra de água/obra = 0–2; credenciais **não** reduzem a nota. Saída JSON validada por `ResumoIA`; JSON inválido → 1 nova tentativa → `None`.
- Antes de codar: usar a skill `claude-api` para escolher o modelo (barato, com saída estruturada) e gravar em `config.yaml: ia_modelo`.

- [ ] **Step 1: Testes:** `test_aderencia_calculo` (2 atende, 1 parcial, 1 nao_atende, 1 verificar → 63 %, "Média"); `test_aderencia_limites` (80 → Alta, 79 → Média, 49 → Baixa); `test_aderencia_sem_itens_sem_dados` (só `verificar` → None, "Sem dados"); `test_prompt_contem_perfil_labplan`; `test_resposta_valida_vira_ResumoIA`; `test_json_invalido_tenta_de_novo_e_retorna_None` (fake responde lixo 2×, conta 2 chamadas); `test_prompt_contem_perfil_e_texto`; `test_fonte_objeto_quando_sem_texto`.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat: leitura do edital por IA`.

### Task 7: Banco Supabase e repositório

**Files:** Create `supabase/migrations/001_init.sql`, `monitor/repo.py`; Test `tests/test_repo_fake.py`

**Interfaces:**
- Tabelas (spec §7.4): `oportunidades` (+ colunas `regional bool`, `alertado_em timestamptz`, `situacao text`, `resumo_ia jsonb`, `relevancia int null`, `aderencia_pct int null`, `aderencia_faixa text null`, `id_controle text unique`), `execucoes(id, tipo, inicio, fim, encontrados, novos, erros jsonb)`, `envios(id, tipo, enviado_em, qtd)`. RLS ligada: `select/update` só para `auth.email() = current_setting('app.dono_email')` (ou tabela `donos`); service key ignora RLS.
- `class Repo(Protocol)`: `upsert(o: Oportunidade) -> bool` (True se novo); `abertas() -> list[Oportunidade]`; `atualizar(id_controle, **campos)`; `marcar_alertado(ids: list[str])`; `registrar_execucao(...)`; `ultimo_envio(tipo: str) -> datetime|None`; `registrar_envio(tipo, qtd)`. Implementações `SupabaseRepo` e `FakeRepo` (memória), ambas em `repo.py`.
- `Oportunidade` = `Contratacao` + `Localizacao` + `categorias`, `relevancia`, `resumo_ia`, `status`, `anotacoes`, `alertado_em`.

- [ ] **Step 1: Testes** (contra `FakeRepo`, mesmo contrato): `test_upsert_novo_e_repetido` (True depois False, sem sobrescrever `status`/`anotacoes` do dono); `test_abertas_exclui_encerrado_e_descartado`.
- [ ] **Step 2–4:** FAIL → implementar → PASS. Aplicar a migração com `supabase db push` (ou SQL editor) quando houver projeto.
- [ ] **Step 5:** commit `feat: schema Supabase e repositório`.

### Task 8: Jobs (checagem, varredura, resumo)

**Files:** Create `monitor/jobs.py`; Test `tests/test_jobs.py`

**Interfaces:**
- Consumes: Tasks 2–7 e `Emailer` da Task 9 (injetado; nos testes um fake que guarda mensagens).
- `checagem(hoje: datetime, deps) -> None`: PNCP abertas (publicadas nos últimos 7 dias) → região → triagem → `upsert` sem IA (`status="Novo"`, `relevancia=None`) → alerta para novos com `encerramento < proxima_quarta(hoje)` e `alertado_em is None` → `marcar_alertado`.
- `varredura(hoje, deps)`: igual, mais IA para todo registro com `relevancia is None`; relevância < 4 → `Descartado auto`; re-consulta `abertas()` via `PNCP.buscar` e atualiza datas/situação; vencidos → `Encerrado`; alerta para encerramento `< proximo_resumo(hoje)` ainda não alertados; registra execução. Falha numa fonte (`FonteIndisponivel`) é registrada e o resto continua.
- `resumo(hoje, deps)`: oportunidades novas desde `ultimo_envio("resumo")` + abertas com `Interesse`, relevância ≥ 4, não encerradas → e-mail → `registrar_envio`.
- CLI: `python -m monitor.jobs {checagem|varredura|resumo}`.

- [ ] **Step 1: Testes:** `test_mesmo_edital_checagem_e_varredura_um_alerta`; `test_adiado_atualiza_data`; `test_revogado_e_vencido_viram_encerrado`; `test_relevancia_baixa_descartado_auto_fora_do_resumo`; `test_fonte_falha_registra_erro_e_continua`; `test_resumo_so_novos_desde_ultimo_envio`.
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat: jobs de checagem, varredura e resumo`.

### Task 9: E-mails

**Files:** Create `monitor/emailer.py`, `monitor/templates/resumo.html.j2`, `alerta.html.j2`; Test `tests/test_emailer.py`

**Interfaces:**
- `render_resumo(ops: list[Oportunidade], painel_url: str, hoje: date) -> tuple[str, str]` (assunto, html); `render_alerta(ops, painel_url) -> tuple[str, str]`; `class Emailer: enviar(assunto, html)` via API Resend (`POST https://api.resend.com/emails`), destinatário `EMAIL_DESTINO`.
- Assuntos: `"Licitações ambientais – resumo de {dd/mm/aaaa} ({n} oportunidades)"` e `"URGENTE: {n} licitação(ões) encerram antes do próximo resumo"`.

- [ ] **Step 1: Testes:** agrupado por categoria na ordem água → licenciamento → ambiental; cada item tem órgão, cidade, distância (ou "regional"), objeto, valor, "Propostas até dd/mm hh:mm", link do edital e link do painel, e "Aderência LabPlan: {faixa} {pct}%"; lista vazia gera "Nenhuma oportunidade nova nesta quinzena".
- [ ] **Step 2–4:** FAIL → implementar → PASS. **Step 5:** commit `feat: e-mails de resumo e alerta`.

### Task 10: Agendamentos no GitHub Actions

**Files:** Create `.github/workflows/checagem.yml`, `varredura.yml`, `resumo.yml`, `.github/workflows/testes.yml`

- [ ] **Step 1:** `testes.yml`: pytest em push/PR (instala `tesseract-ocr tesseract-ocr-por poppler-utils`).
- [ ] **Step 2:** crons — checagem `0 10 * * 1,2,4,5` (07:00 BRT, dias úteis exceto quarta); varredura `0 9 * * 3` (06:00 BRT quarta); resumo `0 10 1,15 * *` (07:00 BRT). Todos com `workflow_dispatch`, secrets do Global Constraints e `concurrency: monitor`.
- [ ] **Step 3:** validar com `actionlint` (ou `act -n`) → sem erros.
- [ ] **Step 4:** commit `ci: agendamentos e testes`.

### Task 11: Painel web

**Files:** Create `painel/` (Vite React TS), `painel/src/lib/supabase.ts`, `painel/src/lib/filtros.ts`, `painel/src/App.tsx`, `painel/src/components/{Login,Contadores,Filtros,CartaoOportunidade,Detalhe}.tsx`, `.github/workflows/painel.yml` (deploy GitHub Pages); Test `painel/src/lib/filtros.test.ts`

**Interfaces:**
- Consumes: tabela `oportunidades` (Task 7) com RLS.
- `filtrar(ops: Oportunidade[], f: {categoria: 'todas'|Categoria, aderencia: 'todas'|Faixa, soPrazoCurto: boolean, status: Status|'ativos', busca: string, cidade?: string}, agora: Date): Oportunidade[]` — `ativos` exclui `Descartado`, `Descartado auto`, `Encerrado`; prazo curto = ≤ 7 dias; ordena por encerramento crescente. `contadores(ops, agora) -> {abertas, fechamEm7, interesse, valorAberto}`.
- Layout e textos conforme protótipo aprovado (https://claude.ai/artifact/CYULZ784vwwoTb1HFYpfq1): faixa de contadores, filtros em pílulas, cartões, painel lateral com resumo IA, botões "Ver edital (PDF)" / "Abrir no PNCP", status e anotações (salvos no Supabase). Login por link mágico; só o e-mail do dono entra. **Aderência LabPlan:** selo no cartão ("Aderência LabPlan: Alta 85 %"), filtro por faixa, e no detalhe o tópico "Aderência LabPlan (pré-classificação)" com tabela exigência · tipo · status · nota (cores: atende verde, parcial âmbar, não atende vermelho, verificar cinza, sempre com texto além da cor).

- [ ] **Step 1: Testes vitest:** filtros por categoria/prazo/status/busca (sem acento e sem caixa), ordenação, contadores.
- [ ] **Step 2–4:** FAIL → implementar → PASS; `npm run build` sem erros.
- [ ] **Step 5:** commit `feat: painel web`.

### Task 12: Leitor da COPASA (isolado)

**Files:** Create `monitor/copasa.py`, fixture `tests/fixtures/copasa_lista.html`; Modify `monitor/jobs.py` (chamar em `try` dentro da varredura); Test `tests/test_copasa.py`

**Interfaces:** `listar_abertas_copasa(http) -> Iterator[Contratacao]` com `fonte="COPASA"`, `id_controle="COPASA-<número>"`; região via regra `regional` da Task 4.

- [ ] **Step 0:** levantar URL e HTML do portal de licitações da COPASA; salvar fixture.
- [ ] **Step 1–4:** testes de parsing (número, objeto, data, link) e `test_html_mudou_levanta_FonteIndisponivel` → implementar (selectolax/bs4) → PASS.
- [ ] **Step 5:** commit `feat: fonte COPASA`.

### Task 13: README de implantação e primeira execução

**Files:** Create `README.md`

- [ ] **Step 1:** passo a passo em português: criar projeto Supabase e aplicar migração; criar usuário dono; chave Anthropic; conta Resend; cadastrar secrets no GitHub; habilitar Pages; rodar `varredura` por `workflow_dispatch`.
- [ ] **Step 2:** executar a varredura manual em produção, conferir `execucoes` sem erro e ao menos a lista de candidatos no painel; ajustar palavras-chave/exclusões com os dados reais.
- [ ] **Step 3:** commit `docs: guia de implantação`.
