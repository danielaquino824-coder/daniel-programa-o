"""Cria, na caixa do Daniel, um rascunho de encaminhamento (ENC) de uma cadeia da Firma
para a Amanda Oliveira, com a análise e a sugestão de resposta de ferramentas/firma_cadeias.json.

O rascunho NÃO é enviado: fica em Rascunhos, dentro da mesma conversa, para o Daniel revisar.

Uso:
    python3 rascunho_cadeia.py --listar
    python3 rascunho_cadeia.py --cadeia <slug>            # cria (ou aponta o que já existe)
    python3 rascunho_cadeia.py --cadeia <slug> --forcar   # cria outro mesmo se já houver
    python3 rascunho_cadeia.py --cadeia <slug> --previa   # só mostra o texto, sem criar nada

Regras:
- Encaminha a mensagem mais recente da conversa (o histórico e os anexos vão junto).
- Para: só a Amanda Oliveira, com menção (@).
- Se a conversa recebeu mensagem depois da análise, o rascunho avisa no topo.
- Se já existe rascunho para a Amanda nessa conversa, não cria outro (salvo --forcar).
"""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_email import Citacao, call, rascunho_encaminhar, token  # noqa: E402

DADOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "firma_cadeias.json")
FORTALEZA = timezone(timedelta(hours=-3))


def _carregar():
    with open(DADOS, encoding="utf-8") as f:
        return json.load(f)


def _quando(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(FORTALEZA)
    return d.strftime("%d/%m às %Hh%M")


def _mensagens(conversa, tk):
    filtro = quote(f"conversationId eq '{conversa}'")
    url = (f"/me/messages?$filter={filtro}&$top=100"
           "&$select=id,subject,from,sentDateTime,isDraft,toRecipients,parentFolderId,webLink")
    _, lixeira = call("GET", "/me/mailFolders/deleteditems?$select=id", None, tk)
    msgs = []
    while url:
        _, r = call("GET", url, None, tk)
        msgs += r.get("value", [])
        url = r.get("@odata.nextLink")
    # o que está na lixeira não conta (nem como rascunho existente, nem como mensagem a encaminhar)
    return [m for m in msgs if m.get("parentFolderId") != lixeira["id"]]


def paragrafos(c, novas):
    p = []
    if novas:
        p.append("<b>Atenção:</b> esta cadeia recebeu mensagem depois da análise abaixo ("
                 + "; ".join(novas) + "). Confira antes de responder.")
    p.append("Com a saída do Eduardo, esta cadeia da Firma passa a ficar com você. "
             "Segue a minha análise e uma sugestão de resposta.")
    p.append("<b>Aguardando:</b> " + c["aguardando"])
    p.append("<b>Situação:</b> " + c["situacao"])
    p.append("<b>O que precisamos responder:</b>")
    p.append(list(c["responder"]))
    if c.get("verificar"):
        p.append("<b>Antes de enviar:</b> " + c["verificar"])
    p.append(f"<b>{c['rotulo']}</b> (ajuste o que for preciso e responda na própria cadeia, "
             "com todos em cópia):")
    p += [Citacao(t) for t in c["sugestao"]]
    p.append("<b>Prazo:</b> " + c["prazo"])
    return p


def criar(slug, forcar=False, previa=False):
    dados = _carregar()
    c = next((x for x in dados["cadeias"] if x["slug"] == slug), None)
    if not c:
        sys.exit(f"Cadeia '{slug}' não existe. Use --listar.")
    nome, email = dados["responsavel"]
    tk = token()
    msgs = _mensagens(c["conversa"], tk)
    if not msgs:
        sys.exit(f"Conversa da cadeia '{slug}' não encontrada na caixa do Daniel.")

    existentes = [m for m in msgs if m.get("isDraft") and any(
        r["emailAddress"]["address"].lower() == email for r in m.get("toRecipients", []))]
    if existentes and not forcar and not previa:
        m = existentes[0]
        print(json.dumps({"status": "ja_existia", "cadeia": slug, "id": m["id"],
                          "assunto": m["subject"], "link": m.get("webLink")}, ensure_ascii=False))
        return

    enviadas = sorted((m for m in msgs if not m.get("isDraft")), key=lambda m: m["sentDateTime"])
    alvo = enviadas[-1]
    novas = [f"{_quando(m['sentDateTime'])}, {m['from']['emailAddress'].get('name') or m['from']['emailAddress']['address']}"
             for m in enviadas if m["sentDateTime"] > c["analise_ate"]]
    ps = paragrafos(c, novas)
    if previa:
        for x in ps:
            print("    " + x if isinstance(x, Citacao) else ("\n".join("  • " + i for i in x) if isinstance(x, list) else x))
            print()
        return
    rid = rascunho_encaminhar(alvo["id"], para=[(nome, email)], paragrafos=ps, mencoes=[(nome, email)])
    _, r = call("GET", f"/me/messages/{rid}?$select=subject,webLink,conversationId", None, tk)
    print(json.dumps({"status": "criado", "cadeia": slug, "id": rid, "assunto": r["subject"],
                      "mesma_conversa": r.get("conversationId") == c["conversa"],
                      "novas_mensagens": novas, "link": r.get("webLink")}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cadeia")
    ap.add_argument("--listar", action="store_true")
    ap.add_argument("--forcar", action="store_true")
    ap.add_argument("--previa", action="store_true")
    a = ap.parse_args()
    if a.listar or not a.cadeia:
        for c in _carregar()["cadeias"]:
            print(f"{c['slug']:24} {c['prioridade']:6} {c['titulo']}")
        return
    criar(a.cadeia.strip().lower(), a.forcar, a.previa)


if __name__ == "__main__":
    main()
