# Monitor de Licitações

## 1. O que o sistema faz

Coletor automático de licitações de monitoramento ambiental (água, efluentes, esgoto, ar, ruído e licenciamento) em Minas Gerais, num raio de 250 km de Divinópolis. Ele busca os editais no PNCP, filtra por palavras-chave, lê o edital com IA (Claude), calcula a aderência ao perfil da LabPlan, grava tudo no Supabase e avisa você por e-mail. Um painel web (GitHub Pages) permite consultar, filtrar e marcar o status de cada oportunidade.

Calendário (horário de Brasília):

| Rotina | Quando | Workflow |
|---|---|---|
| Checagem rápida | seg, ter, qui e sex, 07h | `Checagem diária` |
| Varredura completa | quarta, 06h | `Varredura completa` |
| Resumo por e-mail | dias 1 e 15, 07h | `Resumo por e-mail` |

## 2. Contas necessárias

Todas gratuitas, exceto o uso da API do Claude (estimativa: poucos reais por mês, pois a IA só lê os editais que passam no filtro de palavras-chave).

1. **GitHub** – hospeda o código, roda as rotinas e publica o painel.
2. **Supabase** – banco de dados e login do painel.
3. **Anthropic** – chave de API do Claude (console.anthropic.com).
4. **Resend** – envio dos e-mails (resend.com).

## 3. Supabase

1. Crie um projeto novo no Supabase.
2. Abra **SQL Editor**, cole todo o conteúdo de `supabase/migrations/001_init.sql` e execute.
3. Ainda no SQL Editor, cadastre o e-mail do dono (somente e-mails nesta tabela acessam os dados). Faça isso no Supabase, nunca no repositório:
   ```sql
   insert into donos (email) values ('seu-email@exemplo.com');
   ```
4. Em **Authentication → Users**, crie o usuário dono (mesmo e-mail) ou use o primeiro login do painel.
5. Em **Authentication → URL Configuration**, preencha **Site URL** e **Redirect URLs** com a URL do GitHub Pages (`https://SEU-USUARIO.github.io/NOME-DO-REPOSITORIO/`).
6. Recomendado: depois de criar o usuário dono, desative novos cadastros em **Authentication → Sign In / Providers**, opção **Allow new users to sign up** desligada.
7. Em **Project Settings → API**, anote: **Project URL**, chave **anon** e chave **service_role** (esta última é secreta: nunca vai para o painel nem para o repositório).

## 4. GitHub

Em **Settings → Secrets and variables → Actions → New repository secret**, crie:

| Secret | Onde obter |
|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com → API Keys |
| `SUPABASE_URL` | Supabase → Project Settings → API → Project URL |
| `SUPABASE_SERVICE_KEY` | Supabase → Project Settings → API → chave `service_role` |
| `SUPABASE_ANON_KEY` | Supabase → Project Settings → API → chave `anon` (usada só para compilar o painel) |
| `RESEND_API_KEY` | resend.com → API Keys |
| `EMAIL_DESTINO` | e-mail(s) que receberão os alertas e resumos; vários separados por vírgula (exige domínio verificado na Resend) |
| `PAINEL_URL` | URL do painel publicado (`https://SEU-USUARIO.github.io/NOME-DO-REPOSITORIO/`), usada nos links dos e-mails |
| `EMAIL_REMETENTE` (opcional) | Remetente dos e-mails. O Resend exige domínio verificado para usar remetente próprio. Se vazio, usa `onboarding@resend.dev`, que só entrega para o e-mail da própria conta Resend. |

Depois, em **Settings → Pages**, escolha **Source: GitHub Actions**. O workflow `Painel` publica o painel a cada alteração em `painel/` (ou rode-o manualmente em **Actions**).

## 5. Primeira execução (checklist do dono)

Esta etapa depende das suas contas e chaves e deve ser feita por você:

- [ ] Em **Actions → Varredura completa → Run workflow**, rode manualmente.
- [ ] No Supabase, abra a tabela `execucoes` e confira que a execução terminou sem erros.
- [ ] Abra o painel (URL do GitHub Pages) e faça login com o e-mail do dono.
- [ ] Validar em produção os campos do PNCP: o formato das requisições e respostas foi montado a partir da documentação. Se `execucoes` registrar erros de campos, ajuste `monitor/pncp.py`.
- [ ] Ajuste palavras-chave e exclusões em `config.yaml` conforme o que apareceu (ruído demais ou de menos) e rode de novo.

## 6. Ajustes do dia a dia

- **`config.yaml`**: raio (km), palavras-chave, exclusões e fontes. Alterações valem na próxima execução.
- **`perfil_labplan.yaml`**: perfil usado no cálculo da Aderência LabPlan. Preencha acreditações, parâmetros acreditados, registros CRQ/CREA e equipamentos. Listas vazias aparecem como "a informar"; itens marcados como "verificar" na análise indicam o que ainda falta informar. Quanto mais completo, mais confiável a aderência.
- **COPASA**: a fonte está desativada (`copasa.ativo: false`). Antes de ativar, valide a URL e os seletores com o HTML real do site e só então defina `copasa.ativo: true`.

## 7. Desenvolvimento local

Coletor (Python 3.12):

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

Painel:

```bash
cd painel
cp .env.example .env.local   # preencha VITE_SUPABASE_URL e VITE_SUPABASE_ANON_KEY
npm ci
npm test
npm run dev
```

O OCR (tesseract, pacotes `tesseract-ocr tesseract-ocr-por poppler-utils`) é opcional localmente; os testes e a varredura no GitHub o instalam quando necessário.

## 8. Limitações conhecidas

- O formato do PNCP foi montado pela documentação e precisa ser validado na primeira execução real (item da seção 5).
- A fonte COPASA está desativada e seus seletores são sintéticos, ainda não conferidos com o site real.
- FURNAS/Eletrobras e empresas privadas ficam para a fase 2 (exigem cadastro de fornecedor).

## Dar acesso ao painel para outra pessoa

Instalação única: rode `supabase/migrations/004_usuarios.sql` no *SQL Editor* e, em
*Authentication → Sign In / Providers*, ligue **Allow new users to sign up** e, em *Email*, desligue **Confirm email**.
(Só e-mails autorizados conseguem criar conta; os demais são recusados.)

1. No painel: **👥 Usuários** → digite o e-mail → **Autorizar**.
2. A pessoa abre o painel → **Primeiro acesso? Criar minha senha** → e-mail + senha → **Criar acesso**.
3. O acesso fica salvo no aparelho; só pede a senha de novo depois de **Sair**.

Para tirar o acesso: **👥 Usuários** → **Remover** (apaga a conta e encerra as sessões).

## Instalar como app

O painel é instalável (PWA). No celular: abra o link no Chrome (Android) ou Safari (iPhone)
→ *Adicionar à tela inicial*. No computador: ícone de instalar na barra de endereço do Chrome/Edge.

## Alertas no app (computador e celular Android)

1. Rode `supabase/migrations/002_push.sql` no *SQL Editor* do Supabase.
2. Crie o segredo `VAPID_PRIVATE_KEY` no GitHub (a chave pública correspondente está em `painel/src/lib/push.ts`).
3. Em cada aparelho: abra o painel (de preferência instalado como app) → **🔔 Ativar alertas neste aparelho** → permitir.
4. Teste: *Actions → Testar alertas (app e WhatsApp) → Run workflow*.

Os avisos saem na checagem/varredura quando entram editais novos (não descartados pela IA)
e quando há licitação com prazo curto. O aparelho precisa estar ligado; o aviso fica guardado por até 24 h.
Com **uma** licitação, tocar no aviso abre o painel direto nela.

## Alertas no WhatsApp (CallMeBot)

Os mesmos avisos do app também vão para o WhatsApp de cada pessoa. Gratuito, uso pessoal.

1. Cada pessoa, no próprio celular: salve o contato do CallMeBot e mande a mensagem de ativação,
   seguindo o número e o texto exatos publicados em <https://www.callmebot.com/blog/free-api-whatsapp-messages/>.
2. Em alguns segundos chega a resposta com a **apikey** (um número).
3. No GitHub, crie o segredo `WHATSAPP_DESTINOS` com `numero:apikey` de cada pessoa, separados por vírgula
   (número com 55 + DDD, só dígitos): `5537999990000:1234567,5537988880000:7654321`.
4. Teste: *Actions → Testar alertas (app e WhatsApp) → Run workflow*.

## Aviso de falha

Se a checagem, a varredura ou o resumo falhar, sai um aviso "⚠️ Monitor: falha…" no app e no WhatsApp,
com link para o registro no GitHub. A checagem também mantém os agendamentos ligados (o GitHub
desliga agendamentos de repositório público após 60 dias sem commits).

## Raio de busca (travado no painel)

O raio fica no painel, ao lado de "Alertas": **📍 Raio: 250 km 🔒 Alterar**.
Para mudar: **🔒 Alterar** → digite os km (10 a 600) → **Salvar** → confirme. Vale a partir da próxima checagem/varredura.
Instalação única: rode `supabase/migrations/003_raio.sql` no *SQL Editor* do Supabase. Sem essa tabela, o monitor usa o `raio_km` do `config.yaml`.
A lista de cidades (`monitor/data/municipios_mg.csv`) tem todos os municípios de MG com a distância até Divinópolis; o raio é aplicado na hora da coleta.
