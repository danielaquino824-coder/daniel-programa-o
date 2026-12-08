"""Junta a leitura das publicações (analise*.json) com os dados do e-mail
(rows.json) e grava publicacoes.json no formato {rows, meta} do painel."""
import difflib, glob, hashlib, json, os, re, sys

pasta = sys.argv[1]
lido_em = sys.argv[2]  # ex.: "30/11/2026, 09h40"
# opcional: msgs.json da leitura anterior, para marcar o que é novo
anteriores = {m["id"] for m in json.load(open(sys.argv[3]))} if len(sys.argv) > 3 else None
emails = json.load(open(os.path.join(pasta, "rows.json")))
analise = {}
for f in sorted(glob.glob(os.path.join(pasta, "analise*.json"))):
    for a in json.load(open(f)):
        analise[int(a["n"])] = a

def txt(v):
    return None if v in (None, "", "null") else str(v).strip()

rows, faltando = [], []
for i, e in enumerate(emails, start=1):
    a = analise.get(i)
    if a is None:
        faltando.append(i)
        continue
    aud = a.get("audiencia") or {}
    cats = a.get("categorias") or []
    rows.append({
        "n": i,
        "lido_em": lido_em,
        "data": txt(a.get("data")) or e.get("Data"),
        "processo": txt(a.get("processo")),
        "partes": e.get("partes"),
        "cliente": txt(a.get("cliente")),
        "parte_contraria": txt(a.get("parte_contraria")),
        "polo_cliente": txt(a.get("polo_cliente")),
        "tribunal": txt(a.get("tribunal")) or e.get("Orgão"),
        "instancia": e.get("Instância"),
        "tipo_acao": e.get("Tipo de Ação"),
        "tipo_ato": txt(a.get("tipo_ato")),
        "resumo": txt(a.get("resumo")),
        "providencia": txt(a.get("providencia")),
        "prazo_dias": a.get("prazo_dias") if isinstance(a.get("prazo_dias"), int) else None,
        "prazo_fim": txt(a.get("prazo_fim_estimado")),
        "relevancia": txt(a.get("relevancia")),
        "categorias": "; ".join(cats) if isinstance(cats, list) else txt(cats),
        "audiencia_data": txt(aud.get("data")) if isinstance(aud, dict) else None,
        "audiencia_hora": txt(aud.get("hora")) if isinstance(aud, dict) else None,
        "audiencia_tipo": txt(aud.get("tipo")) if isinstance(aud, dict) else None,
        "audiencia_modo": txt(aud.get("modo")) if isinstance(aud, dict) else None,
        "favoravel": txt(a.get("favoravel_ao_cliente")),
        "alerta_falha": a.get("alerta_falha") is True,
        "motivo_falha": txt(a.get("motivo_falha")) if a.get("alerta_falha") is True else None,
        "gravidade_falha": txt(a.get("gravidade_falha")) if a.get("alerta_falha") is True else None,
        "trecho_chave": txt(a.get("trecho_chave")),
        "responsavel": e.get("Responsável"),
        "realizado": e.get("Realizado"),
        "recebido": e.get("recebido"),
        "link_email": e.get("link"),
        "nova": anteriores is not None and e.get("id") not in anteriores,
    })

# e-mail repetido: mesmo processo, mesma data e mesmo teor de um item anterior
vistos = {}
for r, e in zip(rows, emails):
    r["duplicata_de"] = None
    chave = (r["processo"], r["data"])
    for n0, e0 in vistos.get(chave, []):
        if (difflib.SequenceMatcher(None, e0["complemento"][:1500], e["complemento"][:1500]).ratio() > 0.95
                and difflib.SequenceMatcher(None, e0["descricao"][:3000], e["descricao"][:3000]).ratio() > 0.95):
            r["duplicata_de"] = n0
            break
    vistos.setdefault(chave, []).append((r["n"], e))

# a quem cabe formalizar por e-mail: responsável ("time"), controladoria ou ambos
CTRL = re.compile(r"Lysis|cadastr|controladoria|Realizado|ciência|agend|lançad|lançou|data inválida|vara errada", re.I)

def tem_acao(r):
    p = (r["providencia"] or "").strip().lower()
    return bool(p) and not p.startswith(("nenhuma", "ciência.", "ciência –", "ciência -"))

for r, e in zip(rows, emails):
    r["chave"] = hashlib.sha1(e["id"].encode()).hexdigest()[:16]  # estável entre leituras
    ctrl = r["alerta_falha"] and bool(CTRL.search(r["motivo_falha"] or ""))
    time_ = (r["alerta_falha"] and (not ctrl or tem_acao(r))) or (r["relevancia"] == "crítica" and tem_acao(r))
    if r["responsavel"] == "DANIEL AQUINO MOREIRA":
        time_ = False
    r["email_para"] = None if r["duplicata_de"] else ("ambos" if ctrl and time_ else "controladoria" if ctrl else "time" if time_ else None)

if faltando:
    sys.exit(f"Sem análise para os itens: {faltando}")

meta = [
    {"label": "Origem", "value": "Outlook: Caixa de Entrada / ESTRATÉGICO / Publicações, e-mails não lidos (Lysis)"},
    {"label": "Lido em", "value": lido_em},
    {"label": "Método", "value": "Cada publicação lida e classificada pelo Claude; prazos estimados em dias úteis."},
    {"label": "montar.py", "value": open(os.path.abspath(__file__)).read(), "type": "code", "lang": "python"},
]
json.dump({"rows": rows, "meta": meta}, open(os.path.join(pasta, "publicacoes.json"), "w"), ensure_ascii=False)
print(len(rows), "linhas;", sum(r["alerta_falha"] for r in rows), "alertas;", sum(r["relevancia"] == "crítica" for r in rows), "críticas")
