"""Baixa a skill de escrita do Daniel (peticionamento-raa) do SharePoint e instala na sessão.

Origem: SharePoint RAA, site SERVERFILES, biblioteca "Documentos Compartilhados",
pasta DIREITO PRIVADO/2 - PASTAS INDIVIDUAIS/2 - CIVEL ESTRATEGICO/06. SKILLS
(no computador do Daniel: C:\\Users\\Daniel\\RAA\\SERVFILES - DIREITO PRIVADO\\
2 - PASTAS INDIVIDUAIS\\2 - CIVEL ESTRATEGICO\\06. SKILLS).

Uso:  python3 ferramentas/skill_escrita.py [destino]
Destino padrão: ~/.claude/skills/peticionamento-raa (skill) e ~/.claude/agents (revisores).
Depois de baixar, ler LEIA-ME.md, peticionamento-raa/SKILL.md e as references.
"""
import os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graph_email import call, token

SITE = "raaadv.sharepoint.com:/sites/SERVERFILES"
PASTA = "DIREITO PRIVADO/2 - PASTAS INDIVIDUAIS/2 - CIVEL ESTRATEGICO/06. SKILLS"


def _baixar(url):
    for k in range(5):
        try:
            return urllib.request.urlopen(url, timeout=60).read()
        except Exception:
            time.sleep(2 * (k + 1))
    raise RuntimeError("falha ao baixar arquivo do SharePoint")


def _copiar(tk, drive, item, destino):
    os.makedirs(destino, exist_ok=True)
    _, r = call("GET", f"/drives/{drive}/items/{item}/children?$top=200", None, tk)
    for x in r["value"]:
        alvo = os.path.join(destino, x["name"])
        if "folder" in x:
            _copiar(tk, drive, x["id"], alvo)
        elif not x["name"].endswith(".zip"):
            open(alvo, "wb").write(_baixar(x["@microsoft.graph.downloadUrl"]))


def instalar(base=os.path.expanduser("~/.claude")):
    tk = token()
    _, site = call("GET", f"/sites/{SITE}", None, tk)
    _, drives = call("GET", f"/sites/{site['id']}/drives", None, tk)
    drive = next(d["id"] for d in drives["value"] if d["name"] in ("Documentos Compartilhados", "Documentos", "Shared Documents"))
    _, pasta = call("GET", f"/drives/{drive}/root:/{PASTA}", None, tk)
    tmp = os.path.join(base, "skills", "_06_SKILLS")
    _copiar(tk, drive, pasta["id"], tmp)
    import shutil
    skill = os.path.join(base, "skills", "peticionamento-raa")
    shutil.rmtree(skill, ignore_errors=True)
    shutil.move(os.path.join(tmp, "peticionamento-raa"), skill)
    shutil.copy(os.path.join(tmp, "LEIA-ME.md"), os.path.join(skill, "LEIA-ME.md"))
    agentes = os.path.join(base, "agents")
    os.makedirs(agentes, exist_ok=True)
    for f in os.listdir(os.path.join(tmp, "agentes-revisores")):
        shutil.copy(os.path.join(tmp, "agentes-revisores", f), os.path.join(agentes, f))
    shutil.rmtree(tmp, ignore_errors=True)
    return skill, agentes


if __name__ == "__main__":
    print(*instalar(*(sys.argv[1:2] or [])), sep="\n")
