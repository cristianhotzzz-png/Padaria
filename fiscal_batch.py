"""Import only explicitly accountant-approved fiscal rows, with exact legacy identity."""
import csv,io,re,json
import fiscal_prefill as f
import wlg
import fiscal_checks

class ReviewError(ValueError):pass

def apply(c,text,preview=True):
    if not isinstance(text,str) or len(text)>3_000_000:raise ReviewError('CSV inválido ou muito grande.')
    reader=csv.DictReader(io.StringIO(text.lstrip('\ufeff')),delimiter=';')
    required={'codigo','nome','validacao_contador','evidencia_validacao'}|{k+'_proposto' for k in f.FIELDS}
    if not reader.fieldnames or not required<=set(reader.fieldnames):raise ReviewError('Use o CSV de revisão V8.9, mantendo cabeçalhos e separador ponto e vírgula.')
    rows=list(reader)
    if not rows or len(rows)>1000:raise ReviewError('Quantidade de linhas inválida.')
    catalog={}
    for rid,raw in c.execute("SELECT id,data FROM records WHERE kind='produtos'"):
        p=json.loads(raw);catalog.setdefault(str(p.get('codigo','')),[]).append((rid,p))
    seen=set();updates=[];pending=0;errors=[]
    for row in rows:
        code=str(row.get('codigo') or '').strip();ref=f.REVIEW.get(code)
        if code in seen:errors.append(f'{code}: código duplicado no CSV');continue
        seen.add(code)
        if str(row.get('validacao_contador') or '').strip().lower()!='sim':pending+=1;continue
        try:
            if not ref or row.get('nome')!=ref['nome']:raise ReviewError('identidade não corresponde ao catálogo original')
            matches=catalog.get(code,[])
            if len(matches)!=1:raise ReviewError('produto ausente ou código duplicado no sistema')
            rid,p=matches[0]
            if p.get('nome')!=ref['nome_original'] or p.get('legacy_source')!='COMPANY' or str(p.get('legacy_id'))!=ref['legacy_id']:raise ReviewError('identidade do produto mudou; revise manualmente')
            evidence=str(row.get('evidencia_validacao') or '').strip()
            if not 3<=len(evidence)<=500:raise ReviewError('informe a referência real da revisão pelo contador')
            d={k:str(row.get(k+'_proposto') or '').strip() for k in f.FIELDS}
            if not re.fullmatch(r'[0-9]{8}',d['ncm']):raise ReviewError('NCM inválido')
            if (d['cfop'],d['csosn']) not in (('5101','102'),('5102','102'),('5405','500')):raise ReviewError('CFOP/CSOSN fora dos cenários suportados; não force códigos')
            if d['origem'] not in tuple('012345678'):raise ReviewError('origem inválida')
            if any(d[k] not in ('04','06','07','08','09','99') for k in ('pis','cofins')):raise ReviewError('CST PIS/COFINS fora dos cenários suportados')
            if (d['cest'] and not re.fullmatch(r'[0-9]{7}',d['cest'])) or (d['csosn']=='500' and not d['cest']):raise ReviewError('CEST inválido ou ausente para ST')
            if d['gtin'] and d['gtin']!='SEM GTIN' and not wlg.gtin_valid(d['gtin']):raise ReviewError('GTIN inválido')
            issue=fiscal_checks.cest_issue(d['ncm'],d['cest'])
            if issue:raise ReviewError(issue)
            # User has explicitly attested to a review: software validates formats only.
            new=dict(p,**d);new.update(fiscal_confirmado='sim',revisao_fiscal='Conferência informada pelo administrador: '+evidence);new[f.MARKER]='1'
            updates.append((rid,new))
        except ReviewError as e:errors.append(f'{code}: {e}')
    if errors:raise ReviewError('Nenhuma linha aplicada. '+ '; '.join(errors[:25])+ ('; outros erros' if len(errors)>25 else ''))
    if not preview:
        for rid,p in updates:c.execute("UPDATE records SET data=? WHERE id=? AND kind='produtos'",(json.dumps(p,ensure_ascii=False),rid))
    return {'aprovados':len(updates),'pendentes':pending,'preview':preview}
