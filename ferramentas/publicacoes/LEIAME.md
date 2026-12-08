# Leitor de publicações

Painel: https://claude.ai/artifact/8vScxfe1BSgocSvwBczkJb (artifact do tipo "Data").

## Atualizar o painel

1. `python3 baixar.py <pasta>` – baixa as não lidas da pasta Publicações (não marca como lidas).
2. `python3 -I extrair.py <pasta>/msgs.json <pasta>/rows.json` – separa os campos do Lysis.
3. Leitura: cada publicação é lida e classificada (resumo, providência, prazo, relevância,
   possível falha do time, trecho literal). Uma análise por item, gravada em
   `<pasta>/analise*.json` com o mesmo `n` do rows.json (o que já foi lido antes pode ser
   reaproveitado pelo id do e-mail).
4. `python3 -I montar.py <pasta> "dd/mm/aaaa" [msgs.json da leitura anterior]` – gera
   `publicacoes.json` ({rows, meta}), marca repetidas, novas, `chave` (estável por e-mail) e
   `email_para` (time, controladoria, ambos).
5. Subir `publicacoes.json` como asset do painel e apontar `datasets/publicacoes.source.url`
   para ele (com `updated`). A página está em `painel.html` (store: `files/index.html`).

## Pedidos de rascunho (botão "Gerar rascunho de e-mail")

- Cada clique grava `data/emails/pedidos/<chave>` no banco do painel:
  `{chave, n, processo, partes, destino, responsavel, status: "pendente", pedido_em, pedido_por}`.
- Para atender: listar a coleção `data/emails/pedidos` (ArtifactData), pegar os `pendente`,
  ler a linha da publicação pela `chave` no `publicacoes.json` atual (asset do dataset) e:
  - Destinatários: `time` = responsável; `controladoria` = controladoria@raa.adv.br;
    `ambos` = os dois. Responsáveis: Eduardo Janibelli (eduardo.janibelli@raa.adv.br),
    Mariana Coelho (mariana.coelho@raa.adv.br), Anne Beatriz Castro (anne.beatriz@raa.adv.br),
    Amanda Oliveira (amanda.oliveira@raa.adv.br). Outros: `GET /me/people?$search=`.
  - Cadeia: `ultima_da_cadeia(processo)`; se houver, `rascunho_responder` (só para os
    destinatários acima); se não, `rascunho_novo` com assunto
    "<Tipo de ação> - <processo> - <partes>".
  - Texto no padrão do CLAUDE.md da raiz: menção aos destinatários, o que a publicação
    determinou (trecho como `Citacao`), o problema, o prazo e o pedido. Sem afirmar culpa
    quando o teor não permite: perguntar.
  - NUNCA enviar. Só rascunho.
  - Atualizar o documento: `status: "criado"`, `rascunho_link` (webLink do rascunho),
    `para`, `assunto`, `criado_em` (ou `status: "erro"` com `erro`).
