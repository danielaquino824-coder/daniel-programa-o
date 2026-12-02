"""Cobrança de retorno de e-mails (SLA de 24 horas úteis) para o time do Daniel.

Varre TODAS as pastas da caixa do Daniel (ele está em cópia em tudo) nas últimas
72 horas úteis. É candidato a pendência o e-mail em que alguém do time está no
"Para" e em que ninguém do time (fora quem enviou) escreveu na conversa depois,
se já passaram 24 horas úteis. Sábado e domingo não contam (feriados contam).

O fluxo tem três passos:

    1. python3 cobranca_sla.py --coletar candidatos.json
       Grava os candidatos com o texto novo de cada e-mail (sem o histórico).

    2. Revisão do conteúdo (feita pela sessão do Claude): em cada item do JSON,
       preencher "pendente" (true/false) e "motivo". Opcional: "pessoas" (lista de
       e-mails do time) quando o pedido é dirigido só a alguém do "Para".
       Item sem "pendente": true NÃO é cobrado.

    3. python3 cobranca_sla.py --enviar candidatos.json [--teste]
       Cada colega recebe UM aviso, só para ela, com os e-mails pendentes dela.
       O Daniel e o Paulo não recebem aviso: o Daniel recebe um resumo com tudo
       (avisos enviados, pendências do Paulo e dele, itens descartados na revisão
       e o motivo).
       Com --teste, nada vai ao time: o Daniel recebe um exemplo de aviso e o resumo.

Sem argumentos, só mostra os candidatos na tela (simulação).

Limitação: a rotina só enxerga a caixa do Daniel. Se a pessoa respondeu sem
copiar o Daniel, a resposta não aparece; por isso o aviso pede para desconsiderar
nesse caso.
"""
import datetime as dt
import html
import json
import re
import sys
from collections import defaultdict

from graph_email import call, enviar, token

TIME = {
    "daniel.aquino@raa.adv.br": "Daniel Aquino",
    "paulo@raa.adv.br": "Paulo Magalhães",
    "mariana.coelho@raa.adv.br": "Mariana Coelho",
    "anne.beatriz@raa.adv.br": "Anne Beatriz",
    "eduardo.janibelli@raa.adv.br": "Eduardo Janibelli",
    "amanda.oliveira@raa.adv.br": "Amanda Oliveira",
    "dafiny.sousa@raa.adv.br": "Dafiny Sousa",
    "raissa.leite@raa.adv.br": "Raissa Leite",
}
DANIEL = "daniel.aquino@raa.adv.br"
# Não recebem aviso; aparecem só no resumo enviado ao Daniel
SO_RESUMO = ("daniel.aquino@raa.adv.br", "paulo@raa.adv.br")
JANELA_H = 72  # quanto olhar para trás, em horas úteis
SLA_H = 24     # prazo de retorno, em horas úteis
ASSUNTO_AVISO = "Lembrete: e-mails sem retorno há mais de 24 horas"
ASSUNTO_RESUMO = "Resumo: e-mails do time sem retorno há mais de 24 horas"

# Remetentes e assuntos automáticos, que não pedem resposta
REMETENTES_IGNORADOS = ("sistema@lysis.com.br", "envio@caaceintimacoes.com.br")
TRECHOS_REMETENTE_IGNORADOS = ("noreply", "no-reply", "naoresponda", "nao-responda",
                               "donotreply", "mailer-daemon", "postmaster", "newsletter",
                               "marketing", "notificacao", "notification")
ASSUNTOS_IGNORADOS = ("controle de prazos fatais", "pendências de retorno de e-mail",
                      ASSUNTO_AVISO.lower(), ASSUNTO_RESUMO.lower())
# Pastas da caixa do Daniel que não pedem retorno (nome da pasta, em qualquer nível)
PASTAS_IGNORADAS = ("Publicações", "Controle de Fatais", "Praça da Luz")
PASTAS_SISTEMA_IGNORADAS = ("deleteditems", "junkemail", "drafts", "outbox")
# Atenção: "X-Auto-Response-Suppress" NÃO entra aqui; o Outlook o põe em e-mails normais.
CABECALHOS_AUTOMATICOS = ("list-unsubscribe", "list-id", "auto-submitted")

FORTALEZA = dt.timezone(dt.timedelta(hours=-3))
CAMPOS = ("id,subject,from,toRecipients,ccRecipients,receivedDateTime,sentDateTime,"
          "conversationId,internetMessageId,isDraft,parentFolderId")
TEXTO_MAX = 2500  # caracteres do texto novo guardados para a revisão


def _data(s):
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def horas_uteis(inicio, fim):
    """Horas entre inicio e fim sem contar sábado e domingo (horário de Fortaleza)."""
    d, fim = inicio.astimezone(FORTALEZA), fim.astimezone(FORTALEZA)
    total = 0.0
    while d < fim:
        meia_noite = (d + dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        prox = min(fim, meia_noite)
        if d.weekday() < 5:
            total += (prox - d).total_seconds()
        d = prox
    return total / 3600


def _endereco(destinatario):
    return (destinatario or {}).get("emailAddress", {}).get("address", "").lower()


def _nome(destinatario):
    e = (destinatario or {}).get("emailAddress", {})
    return e.get("name") or e.get("address", "")


def _listar(url, tk):
    itens = []
    while url:
        _, r = call("GET", url, None, tk)
        itens += r["value"]
        url = r.get("@odata.nextLink")
    return itens


def _pastas_ignoradas(tk):
    ids = set()
    for nome in PASTAS_SISTEMA_IGNORADAS:
        _, r = call("GET", f"/me/mailFolders/{nome}?$select=id", None, tk)
        ids.add(r["id"])
    alvo = {p.lower() for p in PASTAS_IGNORADAS}

    def varrer(url):
        for f in _listar(url, tk):
            if f["displayName"].strip().lower() in alvo:
                ids.add(f["id"])
            if f.get("childFolderCount"):
                varrer(f"/me/mailFolders/{f['id']}/childFolders?$top=100")
    varrer("/me/mailFolders?$top=100")
    return ids


def _automatico(m, tk):
    rem = _endereco(m.get("from"))
    assunto = (m.get("subject") or "").lower()
    if rem in REMETENTES_IGNORADOS or any(t in rem for t in TRECHOS_REMETENTE_IGNORADOS):
        return True
    if any(a in assunto for a in ASSUNTOS_IGNORADOS):
        return True
    if m.get("@odata.type", "").endswith("eventMessage"):  # convite de reunião
        return True
    _, r = call("GET", f"/me/messages/{m['id']}?$select=internetMessageHeaders", None, tk)
    for h in r.get("internetMessageHeaders") or []:
        nome, valor = h["name"].lower(), h["value"].lower()
        if nome in CABECALHOS_AUTOMATICOS and not (nome == "auto-submitted" and valor == "no"):
            return True
        if nome == "precedence" and valor in ("bulk", "list", "junk"):
            return True
    return False


def _texto_novo(mid, tk):
    """Só a parte nova da mensagem (sem o histórico citado), em texto puro."""
    _, r = call("GET", f"/me/messages/{mid}?$select=uniqueBody", None, tk,
                headers={"Prefer": 'outlook.body-content-type="text"'})
    t = (r.get("uniqueBody") or {}).get("content", "")
    t = re.sub(r"\n\s*\n+", "\n", t).strip()
    return t[:TEXTO_MAX] + (" [...]" if len(t) > TEXTO_MAX else "")


def coletar(agora=None):
    """Lista os candidatos a pendência (um item por mensagem)."""
    tk = token()
    agora = agora or dt.datetime.now(dt.timezone.utc)
    # busca com folga de calendário (72 h úteis podem atravessar um fim de semana);
    # o corte exato em horas úteis é feito abaixo
    inicio = (agora - dt.timedelta(hours=JANELA_H + 72)).strftime("%Y-%m-%dT%H:%M:%SZ")

    ignoradas = _pastas_ignoradas(tk)
    # /me/messages busca em todas as pastas e subpastas da caixa
    recentes = _listar(f"/me/messages?$filter=receivedDateTime ge {inicio}&$top=100&$select={CAMPOS}", tk)

    # alguém do time no "Para", recebido entre 72 e 24 horas úteis atrás
    candidatos = {}
    for m in recentes:
        if m.get("isDraft") or m.get("parentFolderId") in ignoradas:
            continue
        rem = _endereco(m.get("from"))
        para_time = {_endereco(d) for d in m["toRecipients"]} & TIME.keys()
        para_time.discard(rem)
        if not para_time:
            continue
        idade = horas_uteis(_data(m["receivedDateTime"]), agora)
        if not (SLA_H < idade <= JANELA_H):
            continue
        chave = m.get("internetMessageId") or m["id"]  # mesma mensagem em duas pastas
        candidatos.setdefault(chave, (m, para_time, idade))

    itens, conversas = [], {}
    for chave, (m, para_time, idade) in candidatos.items():
        if _automatico(m, tk):
            continue
        cid = m["conversationId"]
        if cid not in conversas:
            cid_q = cid.replace("'", "''")
            conversas[cid] = _listar(
                f"/me/messages?$filter=conversationId eq '{cid_q}'&$top=100"
                "&$select=from,sentDateTime,isDraft", tk)
        recebido = _data(m["receivedDateTime"])
        rem = _endereco(m.get("from"))
        # respondido = alguém do time (fora quem enviou) escreveu na conversa depois
        respondeu = any(
            not r.get("isDraft") and _endereco(r.get("from")) in TIME
            and _endereco(r.get("from")) != rem and _data(r["sentDateTime"]) > recebido
            for r in conversas[cid])
        if respondeu:
            continue
        itens.append({
            "chave": chave,
            "id": m["id"],
            "assunto": m.get("subject") or "(sem assunto)",
            "remetente": _nome(m.get("from")),
            "remetente_email": rem,
            "recebido": m["receivedDateTime"],
            "horas_uteis": int(idade),
            "para_time": sorted(para_time),
            "para": [_nome(d) for d in m["toRecipients"]],
            "cc": [_nome(d) for d in m.get("ccRecipients", [])],
            "texto": _texto_novo(m["id"], tk),
            "pendente": None,
            "motivo": "",
        })
    itens.sort(key=lambda i: i["recebido"])
    return {"agora": agora.isoformat(), "itens": itens}


def _quem(item):
    return [e for e in (item.get("pessoas") or item["para_time"]) if e in TIME]


def _item(i, com_horas=False):
    local = _data(i["recebido"]).astimezone(FORTALEZA)
    txt = (f"<b>{html.escape(i['assunto'])}</b> – enviado por {html.escape(i['remetente'])} "
           f"em {local:%d/%m} às {local:%H:%M}")
    if com_horas:
        txt += f" ({i['horas_uteis']} horas úteis)"
    return txt + "."


def _texto_tela(i):
    return html.unescape(re.sub(r"</?b>", "", _item(i, True)))


def paragrafos_aviso(itens):
    um = len(itens) == 1
    return [
        ("Identifiquei o e-mail abaixo, com retorno pendente há mais de 24 horas, "
         "prazo do nosso SLA:" if um else
         "Identifiquei os e-mails abaixo, com retorno pendente há mais de 24 horas, "
         "prazo do nosso SLA:"),
        [_item(i) for i in itens],
        "Peço, por gentileza, retorno o quanto antes.",
        "Caso a resposta já tenha sido enviada sem me copiar, peço desconsiderar este aviso.",
    ]


def paragrafos_resumo(por_pessoa, descartados, nao_revisados, teste):
    avisados = sorted((e for e in por_pessoa if e not in SO_RESUMO), key=lambda e: TIME[e])
    partes = ["Resumo da rotina de cobrança de retorno: e-mails das últimas 72 horas úteis "
              "sem resposta há mais de 24 horas úteis (sábado e domingo não contam)."]
    if avisados:
        nomes = ", ".join(f"{TIME[e]} ({len(por_pessoa[e])})" for e in avisados)
        partes.append(("<b>Avisos que seriam enviados (teste):</b> " if teste else
                       "<b>Avisos enviados:</b> ") + nomes + ".")
    else:
        partes.append("Nenhum colega com e-mail pendente além do SLA.")
    for e in avisados:
        partes += [f"<b>{html.escape(TIME[e])}</b> – {len(por_pessoa[e])} pendente(s):",
                   [_item(i, True) for i in por_pessoa[e]]]
    for e in SO_RESUMO:
        if e != DANIEL and e in por_pessoa:
            partes += [f"<b>{html.escape(TIME[e])}</b> (sem aviso, só neste resumo) – "
                       f"{len(por_pessoa[e])} pendente(s):",
                       [_item(i, True) for i in por_pessoa[e]]]
    if DANIEL in por_pessoa:
        partes += [f"<b>Minhas pendências</b> – {len(por_pessoa[DANIEL])}:",
                   [_item(i, True) for i in por_pessoa[DANIEL]]]
    if descartados:
        partes += [f"<b>Descartados na revisão</b> (não cobrados) – {len(descartados)}:",
                   [_item(i) + " <i>Motivo: " + html.escape(i.get("motivo") or "sem motivo") + "</i>"
                    for i in descartados]]
    if nao_revisados:
        partes += [f"<b>Não revisados</b> (não cobrados) – {len(nao_revisados)}:",
                   [_item(i) for i in nao_revisados]]
    return partes


def enviar_avisos(dados, teste=False):
    por_pessoa, descartados, nao_revisados = defaultdict(list), [], []
    for i in dados["itens"]:
        if i.get("pendente") is True:
            for e in _quem(i):
                por_pessoa[e].append(i)
        elif i.get("pendente") is False:
            descartados.append(i)
        else:
            nao_revisados.append(i)

    eu = [(TIME[DANIEL], DANIEL)]
    colegas = sorted((e for e in por_pessoa if e not in SO_RESUMO), key=lambda e: TIME[e])
    if teste:
        # exemplo de aviso (pendências do primeiro colega), mas só para o Daniel
        if colegas:
            enviar(para=eu, assunto="[TESTE] " + ASSUNTO_AVISO,
                   paragrafos=paragrafos_aviso(por_pessoa[colegas[0]]), mencoes=eu)
            print(f"-> exemplo de aviso (pendências de {TIME[colegas[0]]}) enviado só ao Daniel")
    else:
        for e in colegas:
            enviar(para=[(TIME[e], e)], assunto=ASSUNTO_AVISO,
                   paragrafos=paragrafos_aviso(por_pessoa[e]), mencoes=[(TIME[e], e)])
            print(f"-> aviso enviado a {TIME[e]} ({len(por_pessoa[e])})")

    enviar(para=eu, assunto=("[TESTE] " if teste else "") + ASSUNTO_RESUMO,
           paragrafos=paragrafos_resumo(por_pessoa, descartados, nao_revisados, teste))
    print(f"-> resumo enviado ao Daniel (descartados: {len(descartados)}, "
          f"não revisados: {len(nao_revisados)})")


def main(args):
    if "--coletar" in args:
        arq = args[args.index("--coletar") + 1]
        dados = coletar()
        with open(arq, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=1)
        print(f"{len(dados['itens'])} candidato(s) gravado(s) em {arq}")
    elif "--enviar" in args:
        arq = args[args.index("--enviar") + 1]
        with open(arq, encoding="utf-8") as f:
            enviar_avisos(json.load(f), teste="--teste" in args)
    else:
        dados = coletar()
        por_pessoa = defaultdict(list)
        for i in dados["itens"]:
            for e in _quem(i):
                por_pessoa[e].append(i)
        for e in sorted(por_pessoa, key=lambda e: TIME[e]):
            print(f"\n{TIME[e]} <{e}> – {len(por_pessoa[e])} candidato(s):")
            for i in por_pessoa[e]:
                print("   •", _texto_tela(i))
        print(f"\n{len(dados['itens'])} candidato(s), antes da revisão de conteúdo. "
              "Simulação: nada foi enviado.")


if __name__ == "__main__":
    main(sys.argv[1:])
