"""Envio de e-mail pelo Microsoft Graph no padrão do Daniel.

Uso como módulo:
    from graph_email import enviar, Citacao
    enviar(
        para=[("Victor Morais", "victor.morais@raa.adv.br")],
        assunto="Assunto",
        mencoes=[("Victor Morais", "victor.morais@raa.adv.br")],
        paragrafos=["Primeiro parágrafo.", "<b>Rótulo:</b> texto.",
                    Citacao("Art. 724. O corretor terá direito ..."),
                    ["tópico 1", "tópico 2"]],
    )

Credenciais: variáveis MS_GRAPH_CLIENT_ID, MS_GRAPH_TENANT_ID e
MS_GRAPH_REFRESH_TOKEN do ambiente de nuvem. Nunca imprimir os valores.
"""
import base64, html, json, os, re, urllib.parse, urllib.request, uuid

ASSINATURA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assinatura.png")
FONTE = "font-family:'Century Gothic',sans-serif"
CID = "assinatura_raa"


def token():
    t = os.environ["MS_GRAPH_TENANT_ID"]
    data = urllib.parse.urlencode({
        "client_id": os.environ["MS_GRAPH_CLIENT_ID"],
        "grant_type": "refresh_token",
        "refresh_token": os.environ["MS_GRAPH_REFRESH_TOKEN"],
        "scope": "https://graph.microsoft.com/.default offline_access",
    }).encode()
    url = f"https://login.microsoftonline.com/{t}/oauth2/v2.0/token"
    return json.load(urllib.request.urlopen(url, data))["access_token"]


def call(method, path, body=None, tk=None):
    url = path if path.startswith("http") else "https://graph.microsoft.com/v1.0" + path.replace(" ", "%20")
    url = urllib.parse.quote(url, safe=":/?&=$,()'\"%@+")
    req = urllib.request.Request(
        url, method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": "Bearer " + (tk or token()), "Content-Type": "application/json"},
    )
    r = urllib.request.urlopen(req)
    b = r.read()
    return r.status, (json.loads(b) if b else None)


ESTILO = (
    "<style>"
    "p.MsoNormal, li.MsoNormal, div.MsoNormal"
    "{margin:0cm; font-size:11.0pt; font-family:'Century Gothic',sans-serif}"
    "p.MsoListParagraph, li.MsoListParagraph"
    "{margin:0cm 0cm 0cm 36.0pt; font-size:11.0pt; font-family:'Century Gothic',sans-serif}"
    "</style>"
)


RECUO_CITACAO = "141.6pt"  # 4 tabs do Outlook (4 x 35,4 pt)


class Citacao(str):
    """Trecho citado (jurisprudência, artigo de lei, doutrina, trecho de documento...).
    Vai recuado 4 tabs, justificado, mesma fonte e tamanho."""


def _p(conteudo, recuo=None):
    # margem zero também inline, para leitores que ignoram o <style>; sempre justificado
    estilo = (f"margin:0cm 0cm 0cm {recuo}" if recuo else "margin:0cm") + "; text-align:justify"
    return (f'<p class="MsoNormal" style="{estilo}"><span style="{FONTE}; font-size:11.0pt">'
            f'{conteudo}</span></p>')


def _vazio():
    return _p("&nbsp;")


def mencao(nome, email):
    # o id "OWAAM" + GUID é o que faz o Outlook tratar o link como menção (@)
    mid = "OWAAM" + uuid.uuid4().hex.upper()
    return (f'<a id="{mid}" href="mailto:{email}"><span style="{FONTE}; text-decoration:none">'
            f'@{html.escape(nome)}</span></a>')


def corpo_html(paragrafos, mencoes=None):
    """paragrafos: lista de itens, cada um:
      - str (HTML permitido): parágrafo normal;
      - Citacao("..."): citação recuada 4 tabs;
      - list/tuple de str: tópicos com marcador.

    Padrão do Daniel: tudo justificado, parágrafos sem margem, 11 pt,
    UMA linha vazia entre eles.
    """
    partes = []
    if mencoes:
        partes += [_p(", ".join(mencao(n, e) for n, e in mencoes) + ","), _vazio()]
    for item in paragrafos:
        if isinstance(item, (list, tuple)):
            for li in item:
                partes.append(f'<ul type="disc" style="margin-top:0cm; margin-bottom:0cm">'
                              f'<li class="MsoListParagraph" style="margin:0cm; text-align:justify">'
                              f'<span style="{FONTE}; font-size:11.0pt">{li}</span></li></ul>')
                partes.append(_vazio())
        elif isinstance(item, Citacao):
            partes += [_p(item, RECUO_CITACAO), _vazio()]
        else:
            partes += [_p(item), _vazio()]
    partes.append(_p("Atenciosamente,"))
    partes.append(_vazio())
    partes.append(f'<p class="MsoNormal" style="margin:0cm"><img border="0" width="589" height="196" '
                  f'src="cid:{CID}" style="width:6.1354in; height:2.0416in"></p>')
    return ('<html><head><meta http-equiv="Content-Type" content="text/html; charset=utf-8">'
            + ESTILO + '</head><body lang="PT-BR"><div class="WordSection1">'
            + "".join(partes) + "</div></body></html>")


def enviar(para, assunto, paragrafos, mencoes=None, cc=None):
    def rec(lista):
        return [{"emailAddress": {"name": n, "address": e}} for n, e in (lista or [])]
    # quem é mencionado também entra como destinatário (igual ao Outlook)
    para = list(para) + [m for m in (mencoes or []) if m[1] not in {e for _, e in para}]
    msg = {
        "subject": assunto,
        "body": {"contentType": "HTML", "content": corpo_html(paragrafos, mencoes)},
        "toRecipients": rec(para),
        "ccRecipients": rec(cc),
        "attachments": [{
            "@odata.type": "#microsoft.graph.fileAttachment",
            "name": "assinatura.png", "contentType": "image/png",
            "contentId": CID, "isInline": True,
            "contentBytes": base64.b64encode(open(ASSINATURA, "rb").read()).decode(),
        }],
    }
    if not mencoes:
        return call("POST", "/me/sendMail", {"message": msg, "saveToSentItems": True})
    # menção de verdade: cria o rascunho na API beta com a lista "mentions" e envia
    msg["mentions"] = [{"mentioned": {"name": n, "address": e}} for n, e in mencoes]
    tk = token()
    beta = "https://graph.microsoft.com/beta"
    _, rasc = call("POST", beta + "/me/messages", msg, tk)
    return call("POST", f"{beta}/me/messages/{rasc['id']}/send", None, tk)


_DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]
_MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
          "setembro", "outubro", "novembro", "dezembro"]


def _cabecalho_pt(corpo, enviado_utc):
    """Troca o cabeçalho em inglês do Graph (From/Sent/To/Cc/Subject) pelo do Outlook
    em português (De/Enviada em/Para/Cc/Assunto), com horário de Fortaleza (UTC-3)."""
    import datetime
    dt = datetime.datetime.fromisoformat(enviado_utc.replace("Z", "+00:00")) - datetime.timedelta(hours=3)
    data = f"{_DIAS[dt.weekday()]}, {dt.day} de {_MESES[dt.month - 1]} de {dt.year} {dt:%H:%M}"
    corpo = re.sub(r"<b>Sent:</b>[^<]*", f"<b>Enviada em:</b> {data}", corpo, count=1)
    for en, pt in (("From:", "De:"), ("To:", "Para:"), ("Subject:", "Assunto:")):
        corpo = corpo.replace(f"<b>{en}</b>", f"<b>{pt}</b>", 1)
    return corpo


def _anexo_assinatura():
    return {
        "@odata.type": "#microsoft.graph.fileAttachment",
        "name": "assinatura.png", "contentType": "image/png",
        "contentId": CID, "isInline": True,
        "contentBytes": base64.b64encode(open(ASSINATURA, "rb").read()).decode(),
    }


def rascunho_encaminhar(message_id, para, paragrafos, mencoes=None, cc=None):
    """Cria (sem enviar) o encaminhamento de uma mensagem, no padrão do Daniel.

    Mantém o histórico e os anexos originais; o texto novo vai acima, com assinatura.
    Retorna o id do rascunho. Para enviar: enviar_rascunho(id).
    """
    def rec(lista):
        return [{"emailAddress": {"name": n, "address": e}} for n, e in (lista or [])]
    para = list(para) + [m for m in (mencoes or []) if m[1] not in {e for _, e in para}]
    tk = token()
    beta = "https://graph.microsoft.com/beta"
    msg = {"toRecipients": rec(para), "ccRecipients": rec(cc)}
    if mencoes:
        msg["mentions"] = [{"mentioned": {"name": n, "address": e}} for n, e in mencoes]
    _, rasc = call("POST", f"{beta}/me/messages/{message_id}/createForward", {"message": msg}, tk)
    rid = rasc["id"]
    original = rasc["body"]["content"]
    novo = corpo_html(paragrafos, mencoes)
    trecho = novo[novo.index('<div class="WordSection1">') + len('<div class="WordSection1">'):novo.rindex("</div></body>")]
    trecho += '<p class="MsoNormal" style="margin:0cm">&nbsp;</p>'
    i = original.find(">", original.find("<body")) + 1
    corpo = original[:i] + ESTILO + trecho + original[i:]
    _, orig = call("GET", f"{beta}/me/messages/{message_id}?$select=subject,sentDateTime", None, tk)
    corpo = _cabecalho_pt(corpo, orig["sentDateTime"])
    assunto = "ENC: " + orig["subject"]  # padrão do Outlook em português (não "FW:")
    call("PATCH", f"{beta}/me/messages/{rid}",
         {"subject": assunto, "body": {"contentType": "HTML", "content": corpo}}, tk)
    call("POST", f"{beta}/me/messages/{rid}/attachments", _anexo_assinatura(), tk)
    return rid


def rascunho_responder(message_id, para, paragrafos, mencoes=None, cc=None):
    """Cria (sem enviar) a resposta a uma mensagem, na mesma cadeia, no padrão do Daniel.

    Destinatários são SÓ os informados em `para`/`cc` (substituem os da mensagem original).
    Mantém o histórico; assunto "RES: <assunto sem prefixos>". Retorna o id do rascunho.
    """
    def rec(lista):
        return [{"emailAddress": {"name": n, "address": e}} for n, e in (lista or [])]
    para = list(para) + [m for m in (mencoes or []) if m[1] not in {e for _, e in para}]
    tk = token()
    beta = "https://graph.microsoft.com/beta"
    msg = {"toRecipients": rec(para), "ccRecipients": rec(cc)}
    if mencoes:
        msg["mentions"] = [{"mentioned": {"name": n, "address": e}} for n, e in mencoes]
    _, rasc = call("POST", f"{beta}/me/messages/{message_id}/createReply", {"message": msg}, tk)
    rid = rasc["id"]
    original = rasc["body"]["content"]
    novo = corpo_html(paragrafos, mencoes)
    trecho = novo[novo.index('<div class="WordSection1">') + len('<div class="WordSection1">'):novo.rindex("</div></body>")]
    trecho += '<p class="MsoNormal" style="margin:0cm">&nbsp;</p>'
    i = original.find(">", original.find("<body")) + 1
    corpo = original[:i] + ESTILO + trecho + original[i:]
    _, orig = call("GET", f"{beta}/me/messages/{message_id}?$select=subject,sentDateTime", None, tk)
    corpo = _cabecalho_pt(corpo, orig["sentDateTime"])
    base = re.sub(r"^\s*((RES|RE|Re|ENC|FW|Fwd|TR)\s*:\s*)+", "", orig["subject"])
    assunto = "RES: " + base  # padrão do Outlook em português (não "RE:")
    call("PATCH", f"{beta}/me/messages/{rid}",
         {"subject": assunto, "toRecipients": rec(para), "ccRecipients": rec(cc),
          "body": {"contentType": "HTML", "content": corpo}}, tk)
    call("POST", f"{beta}/me/messages/{rid}/attachments", _anexo_assinatura(), tk)
    return rid


def rascunho_novo(para, assunto, paragrafos, mencoes=None, cc=None):
    """Cria (sem enviar) um e-mail novo no padrão do Daniel. Retorna o id do rascunho."""
    def rec(lista):
        return [{"emailAddress": {"name": n, "address": e}} for n, e in (lista or [])]
    para = list(para) + [m for m in (mencoes or []) if m[1] not in {e for _, e in para}]
    msg = {
        "subject": assunto,
        "body": {"contentType": "HTML", "content": corpo_html(paragrafos, mencoes)},
        "toRecipients": rec(para), "ccRecipients": rec(cc),
        "attachments": [_anexo_assinatura()],
    }
    if mencoes:
        msg["mentions"] = [{"mentioned": {"name": n, "address": e}} for n, e in mencoes]
    _, rasc = call("POST", "https://graph.microsoft.com/beta/me/messages", msg)
    return rasc["id"]


def ultima_da_cadeia(processo):
    """Última mensagem (não rascunho) da cadeia de e-mail cujo assunto traz o número do
    processo, ignorando os avisos automáticos do Lysis. Retorna o dict da mensagem ou None."""
    tk = token()
    q = urllib.parse.quote(f'"{processo}"')
    _, r = call("GET", f"/me/messages?$search={q}&$top=50&$select=conversationId,subject", None, tk)
    convs = [m["conversationId"] for m in r["value"]
             if processo in m["subject"] and "lysis" not in m["subject"].lower()
             and "Advogados Associados - " not in m["subject"]]
    ultima = None
    for cid in dict.fromkeys(convs):
        url = "/me/messages?" + urllib.parse.urlencode({
            "$filter": f"conversationId eq '{cid}'",
            "$select": "id,subject,receivedDateTime,isDraft,from", "$top": "100"})
        while url:
            _, r = call("GET", url, None, tk)
            for m in r["value"]:
                if not m["isDraft"] and (ultima is None or m["receivedDateTime"] > ultima["receivedDateTime"]):
                    ultima = m
            url = r.get("@odata.nextLink")
    return ultima


def link_rascunho(rid):
    _, r = call("GET", f"/me/messages/{rid}?$select=webLink,subject,toRecipients,ccRecipients")
    return r


def enviar_rascunho(rid):
    return call("POST", f"https://graph.microsoft.com/beta/me/messages/{rid}/send")
