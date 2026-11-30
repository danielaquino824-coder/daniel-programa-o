# Instruções do Daniel

## Escrita

- Não usar o travessão "—". Usar sempre o meia-risca: –

## Skill de escrita (peticionamento-raa)

- Quando o Daniel pedir a **"skill de escrita"** – e sempre que for redigir ou revisar peça,
  notificação, resposta formal ou e-mail técnico –, usar a skill **peticionamento-raa**.
- Ela fica no SharePoint: site SERVERFILES, biblioteca Documentos Compartilhados, pasta
  `DIREITO PRIVADO/2 - PASTAS INDIVIDUAIS/2 - CIVEL ESTRATEGICO/06. SKILLS` (no computador
  do Daniel: `C:\Users\Daniel\RAA\SERVFILES - DIREITO PRIVADO\2 - PASTAS INDIVIDUAIS\
  2 - CIVEL ESTRATEGICO\06. SKILLS`).
- Instalar na sessão com `python3 ferramentas/skill_escrita.py` (baixa pelo Graph para
  `~/.claude/skills/peticionamento-raa` e os revisores para `~/.claude/agents`). Ler o
  `LEIA-ME.md`, o `SKILL.md` e as `references/` antes de escrever, e seguir o fluxo de
  revisão por agentes que a skill descreve.
- Sempre baixar de novo a cada sessão: a versão do SharePoint é a que vale.

## E-mail e Microsoft 365: sempre pelo Microsoft Graph

- **Desde 30/11/2026, o Daniel não usa mais o conector da Microsoft.** Em qualquer chat,
  toda tarefa de e-mail e do Microsoft 365 (Outlook, calendário, OneDrive, SharePoint,
  To Do, contatos) é feita pelo **Microsoft Graph API**, direto da sessão.
- **Nunca usar o conector da Microsoft (Outlook/Microsoft 365) nem o Cofre (Cofre_RAA)**
  para isso, mesmo que estejam disponíveis na sessão.
- Credenciais já estão no ambiente de nuvem: `MS_GRAPH_CLIENT_ID`, `MS_GRAPH_TENANT_ID`,
  `MS_GRAPH_REFRESH_TOKEN`. Gerar o token com `grant_type=refresh_token` em
  `https://login.microsoftonline.com/<tenant>/oauth2/v2.0/token`. Nunca imprimir os valores.
- Conta: daniel.aquino@raa.adv.br (Rocha, Araújo & Arraes Advogados – domínio `raa.adv.br`).
- Para achar o e-mail de alguém: `GET /me/people?$search=<nome>`.
- Script pronto: `ferramentas/graph_email.py` (função `enviar`), que já aplica o padrão abaixo.

## Padrão de formatação dos e-mails

Tirado dos e-mails que o Daniel envia pelo Outlook:

- Corpo em **HTML**, fonte **Century Gothic 11 pt** em todo o texto.
- **Espaçamento (igual ao Outlook):** parágrafos com **margem zero** (`p.MsoNormal {margin:0cm}`
  no `<style>` do `<head>` e também `margin:0cm` inline). O espaço entre parágrafos vem
  **só** de um parágrafo vazio (`&nbsp;`). Sem essa regra o leitor de e-mail aplica a margem
  padrão e o espaçamento fica dobrado.
- **Texto justificado em tudo** (parágrafos, tópicos e citações).
- **Citações** (jurisprudência, artigo de lei, doutrina, trecho de contrato ou documento,
  citações em geral): parágrafo próprio, **recuado 4 tabs** (`margin-left:141.6pt`),
  justificado, mesma fonte e tamanho, com linha vazia antes e depois.
  No script: `Citacao("...")`.
- **Abertura com menção (arroba)**: `@Nome Sobrenome,` como link `mailto:` sem sublinhado.
  Quem é mencionado também entra como destinatário.
- Para ser **menção de verdade** (e não só link), são necessárias duas coisas:
  o link com `id="OWAAM<GUID em hex maiúsculo>"` e a mensagem criada na API **beta**
  (`POST /beta/me/messages`) com a lista `mentions`, enviada depois com `/send`.
  O `ferramentas/graph_email.py` já faz isso.
- No `style`, escrever a fonte com aspas simples (`font-family:'Century Gothic',sans-serif`);
  aspas duplas quebram o atributo e a fonte some.
- **Uma linha em branco entre cada parágrafo** (inclusive após a menção e entre tópicos).
  Exceção comum: saudação curta seguida direto da frase seguinte (ex.: "Prezados," / "Bom dia! Tudo bem?").
- Frases curtas e diretas. Rótulos em negrito no início do parágrafo quando ajudam
  (ex.: **Tese:**, **Números:**, **Chance:**).
- Listas com marcadores (•) para itens.
- Tratamento "o senhor" para sócios/superiores quando for o caso.
- Fecho: `Atenciosamente,` + linha em branco + assinatura.
- Assunto de resposta/encaminhamento no padrão do Outlook em português: `RES:` e `ENC:`.
- **Encaminhar:** `rascunho_encaminhar(id, para, paragrafos, mencoes)` cria o rascunho
  (com histórico e anexos originais, assunto `ENC: <assunto original>` e cabeçalho em
  português: De / Enviada em / Para / Cc / Assunto, horário de Fortaleza); depois
  `enviar_rascunho(id)`.

## Assinatura

- A assinatura é a **imagem** `ferramentas/assinatura.png` (1350×450), inserida **inline**
  (anexo com `isInline: true` e `contentId`, referenciada por `cid:`) e exibida em 589×196 px.
- Conteúdo da imagem, caso precise da versão em texto:

  **DANIEL AQUINO MOREIRA** – Coordenador – OAB/CE 45.717
  +55 85 99222 5399 · daniel.aquino@raa.adv.br
  **ROCHA, ARAÚJO & ARRAES ADVOGADOS**
  Fortaleza – CE: Av. Santos Dumont – 1687, 7º andar – Aldeota / 60150-160 – +55 85 3264-1659
  São Paulo – SP: Av. Pres. Juscelino Kubitschek – 1327, 4º andar – Itaim Bibi / 04543-011 – +55 11 92062-1244
  @raa.advogados | raa.adv.br
