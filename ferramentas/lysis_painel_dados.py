"""Converte a saída de lysis_acompanhamento.js nos 3 arquivos do painel.

Uso:
    python3 ferramentas/lysis_painel_dados.py <acomp.json> <pasta_saida>

Gera, na pasta de saída (sempre FORA do repositório, que é público):
    processos.json   – uma linha por processo acompanhado
    andamentos.json  – últimos andamentos de cada processo
    eventos.json     – eventos de acompanhamento no A Fazer
Cada arquivo é {"rows": [...], "meta": [...]}, o formato que o painel lê.
"""
import collections, datetime, json, os, sys

LYSIS = "https://www.lysis.com.br/Paginas/ProcessoEditar.aspx?Isn="


def iso(d):
    try:
        return datetime.datetime.strptime(d, "%d/%m/%Y").date().isoformat()
    except Exception:
        return None


def limpa(t, n=600):
    t = (t or "").strip()
    return t if len(t) <= n else t[: n - 1] + "…"


def main(origem, destino):
    d = json.load(open(origem))
    gerado = datetime.datetime.fromisoformat(d["geradoEm"].replace("Z", "+00:00"))
    hoje = (gerado - datetime.timedelta(hours=3)).date()  # Fortaleza
    meta = [
        {"label": "Origem", "value": f"Lysis – A Fazer não realizado de {d['responsavel']}, eventos de acompanhamento, e a grade de andamentos de cada processo"},
        {"label": "Consultado em", "value": (gerado - datetime.timedelta(hours=3)).strftime("%d/%m/%Y %H:%M") + " (Fortaleza)"},
        {"label": "Novidades desde", "value": d["desde"]},
        {"label": "Gerado por", "value": "ferramentas/lysis_acompanhamento.js e ferramentas/lysis_painel_dados.py"},
    ]
    procs, andas, evs = [], [], []
    ordem_freq = ["Diário", "Semanal", "Quinzenal", "Mensal", "Periódico", "Sem frequência"]
    for p in d["processos"]:
        freqs = [e["frequencia"] for e in p["eventos"]]
        freq = sorted(set(freqs), key=ordem_freq.index)[0]
        u = p.get("ultimoAndamento") or {}
        u_iso = iso(u.get("data"))
        dias = (hoje - datetime.date.fromisoformat(u_iso)).days if u_iso else None
        prox = p.get("proximoEvento")
        procs.append({
            "pasta": p["pasta"],
            "numero": p.get("numero") or "",
            "titulo": p["titulo"],
            "fase": p.get("fase") or "",
            "instancia": p.get("ultimaInstancia") or "",
            "frequencia": freq,
            "eventos_afazer": len(p["eventos"]),
            "proximo_evento": iso(prox),
            "ultimo_data": u_iso,
            "ultimo_tipo": u.get("tipo") or "",
            "ultimo_descricao": limpa(u.get("descricao")),
            "ultimo_complemento": limpa(u.get("complemento"), 300),
            "dias_sem_andamento": dias,
            "novidades": len(p.get("novidades") or []),
            "link": LYSIS + p["isn"],
            "novidades_desde": iso(d["desde"]),
            "consultado_em": (gerado - datetime.timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M"),
        })
        novas = {(a["data"], a["descricao"]) for a in p.get("novidades") or []}
        for i, a in enumerate(p.get("andamentos") or []):
            andas.append({
                "id": f"{p['pasta']}-{i}",
                "pasta": p["pasta"],
                "data": iso(a["data"]),
                "tipo": a.get("tipo") or "",
                "descricao": limpa(a.get("descricao")),
                "complemento": limpa(a.get("complemento"), 300),
                "novo": (a["data"], a["descricao"]) in novas,
            })
        for i, e in enumerate(p["eventos"]):
            evs.append({
                "id": f"{p['pasta']}-{i}",
                "pasta": p["pasta"],
                "data": iso(e.get("data")),
                "tipo": e.get("tipo") or "",
                "descricao": e.get("descricao") or "",
                "frequencia": e["frequencia"],
                "observacao": limpa(e.get("observacao"), 300),
            })
    procs.sort(key=lambda r: (r["novidades"] == 0, -(int((r["ultimo_data"] or "0000-00-00").replace("-", "")))))
    os.makedirs(destino, exist_ok=True)
    for nome, rows in (("processos", procs), ("andamentos", andas), ("eventos", evs)):
        json.dump({"rows": rows, "meta": meta}, open(os.path.join(destino, nome + ".json"), "w"), ensure_ascii=False)
    print(f"OK: {len(procs)} processos, {len(andas)} andamentos, {len(evs)} eventos -> {destino}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
