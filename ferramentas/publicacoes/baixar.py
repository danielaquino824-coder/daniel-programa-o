"""Baixa os e-mails NÃO LIDOS da pasta Caixa de Entrada > ESTRATÉGICO > Publicações
(enviados pelo Lysis) e grava em <pasta>/msgs.json. Não marca nada como lido.

Uso: python3 baixar.py <pasta_saida>
"""
import json, os, sys, urllib.parse, urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from graph_email import token  # noqa: E402

PASTA_PUBLICACOES = ("AAMkADVjZmIwZDMxLTA4MmItNGYyYS1iYTNjLWY0MmQ5MDNiYWQxOAAuAAAAAACxUQHk"
                     "TTDAQr6P0oSmX2xHAQCEEdyKsNcYT5Tyv2AkE09BAAALlCChAAA=")

saida = sys.argv[1]
os.makedirs(saida, exist_ok=True)
tk = token()
url = (f"https://graph.microsoft.com/v1.0/me/mailFolders/{PASTA_PUBLICACOES}/messages?"
       + urllib.parse.urlencode({"$filter": "isRead eq false", "$top": "50",
                                 "$select": "id,subject,from,receivedDateTime,body,hasAttachments,webLink"}))
msgs = []
while url:
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tk,
                                               "Prefer": 'outlook.body-content-type="text"'})
    r = json.load(urllib.request.urlopen(req))
    msgs += r["value"]
    url = r.get("@odata.nextLink")
json.dump(msgs, open(os.path.join(saida, "msgs.json"), "w"), ensure_ascii=False)
print(len(msgs), "não lidas")
