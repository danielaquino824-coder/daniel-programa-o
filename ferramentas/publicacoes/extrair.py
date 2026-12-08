import json,re,sys
m=json.load(open(sys.argv[1]))
CAMPOS=['Tipo de Evento','Instância','Orgão','Data','Tipo de Ação','Natureza','Tipo de Objeto','Solicitante','Responsável','Realizado']
rows=[]
for x in sorted(m,key=lambda x:x['receivedDateTime']):
    b=x['body']['content'].replace('\r','')
    d={'id':x['id'],'recebido':x['receivedDateTime'],'assunto':x['subject'],'link':x['webLink']}
    lines=b.split('\n')
    d['partes']=lines[1].strip() if len(lines)>1 else ''
    for c in CAMPOS:
        mm=re.search(r'^'+re.escape(c)+r'\s+(.*)$',b,re.M)
        d[c]=mm.group(1).strip() if mm else ''
    desc=re.search(r'^Descrição\s*\n(.*?)^Complemento',b,re.M|re.S)
    comp=re.search(r'^Complemento\s+(.*?)Para mais detalhes do processo',b,re.M|re.S)
    d['descricao']=re.sub(r'\s+',' ',desc.group(1)).strip() if desc else ''
    d['complemento']=re.sub(r'\s+',' ',comp.group(1)).strip() if comp else ''
    if not desc and not comp:
        d['bruto']=re.sub(r'\s+',' ',re.sub(r'<https?://[^>]+>','',b))[:20000]
    rows.append(d)
json.dump(rows,open(sys.argv[2],'w'),ensure_ascii=False,indent=1)
