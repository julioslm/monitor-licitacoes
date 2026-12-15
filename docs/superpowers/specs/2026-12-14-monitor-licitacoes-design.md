# Monitor de Licitações – Análise de Água e Meio Ambiente (Divinópolis +200 km)

Data: 2026-12-14 · Status: aprovado pelo dono – pronto para o plano

## 1. Intenção (o porquê)

O dono opera um laboratório de **monitoramento ambiental**: efluentes líquidos, água,
esgoto, qualidade do ar, ruído e demais serviços que exigem monitoramento ambiental, e e quer
**não perder nenhuma licitação relevante** na sua região de atuação. Hoje a busca é
manual, espalhada em dezenas de sites. O sistema deve encontrar os editais
automaticamente, ler o edital, dizer se vale a pena e mostrar tudo num painel onde o
dono acompanha cada oportunidade até ganhar ou perder.

## 2. Objetivos

1. **Varredura semanal** toda **quarta-feira**, buscando editais/contratações **com
   propostas abertas**.
2. **Área:** somente **Minas Gerais**, municípios a até **200 km de Divinópolis**
   (distância em linha reta). Foco declarado: Centro-Oeste de MG e sentido Sul de Minas
   (Bambuí, Oliveira, São Tiago etc.). A região metropolitana de BH entra por estar no raio
   (o dono pode excluir depois – ver §8).
3. **Categorias de interesse** (um edital pode ter mais de uma):
   - 💧 `agua` – análises laboratoriais de água: potabilidade (Portaria GM/MS 888/2021),
     físico-química, bacteriológica, efluentes/esgoto, monitoramento de mananciais, ETA/ETE.
   - 🌿 `licenciamento` – licenciamento ambiental: LP/LI/LO, LAS, LAC, EIA/RIMA, RCA/PCA,
     regularização ambiental junto a SEMAD/FEAM/SUPRAM, renovação de licenças.
   - 🌎 `ambiental` – monitoramento ambiental (qualidade do ar, ruído, solo, águas
     subterrâneas, efluentes atmosféricos) e áreas afins: outorga de uso de água (IGAM),
     PRAD, PGRS, inventário florestal, CAR, consultoria/assessoria ambiental, estudos
     hidrogeológicos, monitoramento de qualidade do ar/solo/ruído.
4. **Leitura do edital por IA:** baixar o edital (PDF/ZIP), extrair texto (OCR se
   escaneado) e gerar: categoria(s), nota de relevância 0–10, objeto resumido, valor
   estimado, data/hora de abertura das propostas, prazo do contrato, parâmetros/serviços
   pedidos, exigências de habilitação técnica (ex.: ISO/IEC 17025, CRQ, ART, atestados),
   documentos exigidos, modalidade e plataforma de disputa, link de origem.
5. **Painel web** (funciona no celular, login só do dono):
   - contadores: abertas · fecham em 7 dias · marcadas com interesse;
   - filtros: categoria, cidade, prazo, status, busca por texto;
   - cartão por oportunidade: órgão, cidade, distância de Divinópolis, objeto, data de
     abertura (com aviso ⚠ quando faltam ≤ 10 dias), valor, exigências-chave, relevância;
   - ações: ver edital (PDF), ver resumo IA, mudar status;
   - **status:** Novo → Interesse → Proposta enviada → Ganho / Perdido, ou Descartado.
   - detalhe da oportunidade com o resumo completo da IA e anotações livres do dono.
6. **E-mails:**
   - **Resumo quinzenal** nos dias **1º e 15** de cada mês: oportunidades abertas
     novas desde o último resumo + lembrete das marcadas com "Interesse", com link para o
     painel.
   - **Alerta de urgência** na quarta-feira: somente quando um edital novo **fecha antes
     do próximo resumo quinzenal** (senão seria perdido).

## 3. Não-objetivos (v1)

- FURNAS/Eletrobras e empresas privadas (exigem cadastro de fornecedor em portais
  próprios) – **fase 2**.
- Envio automático de propostas ou participação em pregões.
- Mapa de oportunidades – fica para depois.
- Multiusuário / equipe.

## 4. Anti-objetivos (seria fracasso mesmo funcionando)

- **Perder um edital relevante** da região que estava publicado no PNCP.
- **Ruído:** e-mails/painel cheios de editais irrelevantes (ex.: compra de "água mineral",
  "caminhão-pipa", obras de rede de água). A triagem deve separar *serviço de análise /
  serviço ambiental* de *compra de água ou obra*.
- Avisar de um edital já vencido como se estivesse aberto.
- Custos mensais surpresa (meta: hospedagem R$ 0; IA na casa de poucos reais/mês).
- Expor dados do dono publicamente (painel sem login, chaves no repositório).

## 5. Restrições

- Fontes públicas, sem login, consultadas com educação (limite de requisições, pausa entre
  chamadas, user-agent genérico).
- Rodar sem servidor próprio, sem custo fixo.
- Segredos (chaves de API, senha de e-mail) apenas em secrets do GitHub/Supabase.
- Datas e horários em America/Sao_Paulo.

## 6. Abordagens consideradas

| Abordagem | Prós | Contras |
|---|---|---|
| **1. Coletor Python no GitHub Actions + Supabase + painel web estático** ✅ escolhida | grátis, previsível, painel com login e status, fácil de manter | precisa montar 3 peças (coletor, banco, painel) |
| 2. App completo no Lovable + Supabase | painel bonito rápido | custo de créditos, lógica de coleta/IA menos controlável |
| 3. Tarefa agendada do Claude fazendo a busca | começa em minutos | resultado varia, depende de liberar rede, sem painel |

O dono escolheu a **opção 1, com painel**.

## 7. Como funciona (decisões tomadas)

### 7.1 Fontes
1. **PNCP – Portal Nacional de Contratações Públicas** (fonte principal). Pela Lei
   14.133/2021 prefeituras, SAAEs, autarquias e consórcios publicam ali, mesmo quando a
   disputa ocorre em BLL, Licitanet, Portal de Compras Públicas, Compras MG etc.
   API pública de consulta (sem login), ex.:
   - `GET https://pncp.gov.br/api/consulta/v1/contratacoes/proposta` com `dataFinal`,
     `uf=MG`, `codigoMunicipioIbge`, `codigoModalidadeContratacao`, `pagina`,
     `tamanhoPagina` – contratações com recebimento de propostas aberto;
   - arquivos do edital: `GET https://pncp.gov.br/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/arquivos`.
   *(Parâmetros obrigatórios e códigos de modalidade devem ser confirmados no Swagger do
   PNCP pelo construtor.)* Incluir também dispensas eletrônicas (avisos de contratação
   direta), comuns para análises de água de pequeno valor.
2. **COPASA** – portal de licitações próprio (estatal, Lei 13.303). Leitor (scraper)
   específico; URL e estrutura a levantar pelo construtor. Filtrar por localidade no raio.
3. Fase 2: Eletrobras/FURNAS, privadas, agregadores.

### 7.2 Lista de municípios
Gerada uma vez a partir das coordenadas oficiais dos municípios (IBGE) e guardada no
repositório: todos os municípios de MG com distância haversine ≤ 200 km da sede de
Divinópolis, com código IBGE e distância em km. Raio e exclusões configuráveis num
arquivo de configuração.

### 7.3 Triagem em duas etapas
1. **Filtro por palavras-chave** no objeto da contratação (lista por categoria +
   lista de exclusão: "água mineral", "garrafão", "caminhão-pipa", "hidrômetro",
   "rede de distribuição", "pavimentação" etc.). Barato, roda em tudo.
2. **IA (Claude)** só nos que passaram: lê objeto + texto do edital, confirma categoria,
   dá relevância 0–10 e extrai os campos do §2.4 em JSON validado. Editais com relevância
   < 4 ficam no banco como "Descartado automaticamente" (visíveis por filtro, fora dos
   e-mails) – para o dono auditar falsos negativos.

### 7.4 Dados (Supabase / Postgres)
- `oportunidades`: id de controle da fonte (ex.: `numeroControlePNCP`, chave única para
  não repetir), fonte, órgão, CNPJ, município, código IBGE, distância_km, modalidade,
  objeto, valor_estimado, data_publicacao, data_abertura_propostas,
  data_encerramento_propostas, link_origem, link_edital, categorias[], relevancia,
  resumo_ia (JSON), status, anotacoes, criado_em, atualizado_em.
- `execucoes`: log de cada varredura (quando, quantos encontrados/novos/erros).
- `envios`: log de e-mails enviados (para saber "desde o último resumo").
- Segurança: Row Level Security – só o usuário dono autenticado lê/escreve; o coletor usa
  a chave de serviço (secret).

### 7.5 Agendamentos (GitHub Actions, cron em UTC)
- Varredura: quartas ~06:00 BRT (09:00 UTC). Ao final, calcula urgentes e envia alerta
  se houver.
- Resumo quinzenal: dias 1 e 15 ~07:00 BRT (10:00 UTC).
- Também executável manualmente (workflow_dispatch) para testes.

### 7.6 Painel
Página web estática (React/Vite) publicada de graça (GitHub Pages ou Vercel), lendo o
Supabase com login por link mágico no e-mail do dono (apenas esse e-mail é permitido).
Layout conforme esboço aprovado:

```
Monitor de Licitações · Divinópolis +200km   [Atualizado qua]
[Abertas: 12] [Fecham em 7 dias: 3] [Interesse: 4]
Filtros: (Categoria) (Cidade) (Prazo) (Status) busca
💧 SAAE Bambuí · 118 km           Abertura 22/12 ⚠ 8 dias
Análises físico-químicas e bacteriológicas – 12 meses
Valor est. R$ 180.000 · Exige ISO 17025 · Relevância 9/10
[Ver edital PDF] [Resumo IA] [⭐ Interesse] [✗ Descartar]
```
Ordenação padrão: abertas por data de abertura mais próxima.

### 7.7 E-mail
HTML simples, uma linha/cartão por oportunidade (mesmos campos do painel), agrupado por
categoria, com link para o painel e para o edital. Destinatário configurado em secret.

## 7.8 Respostas do dono (2026-12-15)
- **Serviços do laboratório (perfil para a IA):** monitoramento de efluentes líquidos,
  água, esgoto, qualidade do ar, ruído e qualquer serviço que exija monitoramento
  ambiental. Esses temas recebem relevância alta; licenciamento e demais áreas
  ambientais entram com relevância média (o monitoramento costuma vir junto).
  Credenciais (ISO 17025 etc.) não foram informadas: a IA **mostra** as exigências de
  habilitação, mas **não descarta** edital por causa delas.
- **Checagem rápida diária aprovada:** todo dia útil (~07:00 BRT), sem IA, o coletor
  consulta o PNCP só pelas palavras-chave. Se achar edital novo que encerra antes da
  próxima varredura de quarta, grava no banco e manda o alerta de urgência na hora
  (a IA lê esse edital na quarta, ou logo em seguida se o custo permitir). A varredura
  completa com IA continua às quartas.

## 7.9 Aderência LabPlan – pré-classificação da proposta (pedido do dono, 2026-12-15)
O laboratório do dono chama-se **LabPlan**. Para cada edital, a IA compara as exigências
(serviços/parâmetros, habilitação técnica, acreditações, registros, equipamentos, prazos de
entrega, abrangência geográfica) com o **perfil LabPlan** (`perfil_labplan.yaml`, editável pelo
dono) e produz:
- por exigência: `atende` · `parcial` · `nao_atende` · `verificar` (perfil não informa) + nota curta;
- **nível de aderência** 0–100 % = (atende + 0,5·parcial) / (total − verificar), e faixa
  **Alta** (≥ 80 %), **Média** (50–79 %), **Baixa** (< 50 %); com 0 exigências avaliáveis → "Sem dados".
- O cálculo do % é feito em código a partir da lista (não pela IA), para ser reprodutível.
- Painel: selo "Aderência LabPlan: Alta 85 %" no cartão; no detalhe, tópico **"Aderência
  LabPlan (pré-classificação)"** com a tabela de exigências e o status de cada uma; filtro por faixa.
- E-mails mostram a faixa e o %.
- Não descarta edital: é apoio à decisão. Itens `verificar` indicam o que completar no perfil.
- Perfil inicial: serviços do §7.8; acreditações, parâmetros acreditados, registros (CRQ/CREA),
  equipamentos e limites ficam como "a informar" até o dono preencher.

## 7.10 Decisões do autor após revisão (chamadas minhas – o dono pode corrigir)
- **Prazo = encerramento das propostas** (`dataEncerramentoProposta` no PNCP). O painel mostra
  "Propostas até dd/mm hh:mm" e a contagem regressiva usa esse campo; `dataAberturaProposta`
  fica só como informação.
- **Localização:** a consulta puxa **todo MG** (menos chamadas que por município) e mantém o
  edital se (a) o órgão comprador está em município do raio, **ou** (b) o objeto/edital cita
  município do raio (órgãos estaduais como SEMAD/IGAM/FEAM, consórcios, contratos regionais).
  Casos (b) aparecem com a etiqueta "regional" e distância do município citado mais próximo.
- **Atualização de registros:** cada varredura re-consulta as oportunidades ainda abertas e
  atualiza datas e situação (suspenso, revogado, adiado). Quando o prazo passa sem ação do dono,
  o status vira automaticamente **Encerrado**. Fluxo final:
  Novo → Interesse → Proposta enviada → Ganho/Perdido; Descartado; Encerrado (automático).
- **COPASA:** fica no v1 como **última etapa**, isolada (se o leitor quebrar, o resto segue).
  Editais regionais/estaduais seguem a mesma regra (b) acima.

## 8. Deixado para o construtor (decidir e registrar)
- Provedor de e-mail (ex.: Resend plano grátis ou SMTP do Gmail com senha de app).
- Modelo Claude e prompt de extração (consultar a skill `claude-api`; modelo barato para
  triagem, prompt com saída JSON validada); limite de páginas/caracteres por edital.
- Biblioteca de PDF/OCR.
- Hospedagem exata do painel (GitHub Pages × Vercel).
- Lista inicial de palavras-chave e exclusões (começar pela do §7.3 e ajustar com dados
  reais da primeira varredura).
- Como lidar com edital que vem só como link para outra plataforma (guardar o link e
  resumir pelo objeto).

## 9. Pendências do dono antes de colocar no ar
- Criar contas grátis: GitHub, Supabase, provedor de e-mail; chave da API do Claude.
- Confirmar se a região metropolitana de BH fica no raio ou é excluída.
- Fase 2: cadastro como fornecedor na Eletrobras e em empresas privadas de interesse.
