"""Apply accountant-supplied data once per matching original catalog item."""
import csv,json,re
from pathlib import Path
import fiscal_prefill as f
import fiscal_checks
import wlg
MARKER='fiscal_revision_v90'
SOURCE=Path(__file__).with_name('REVISAO_CONTADOR_ORIGINAL.csv')
with SOURCE.open(encoding='utf-8-sig',newline='') as file:
    entries=list(csv.DictReader(file,delimiter=';'))
assert len(entries)==len(f.REVIEW)==311
REV={r['codigo']:r for r in entries}
assert len(REV)==311 and set(REV)==set(f.REVIEW)
def data(r):
    return {k:r[k+'_proposto'].strip() for k in f.FIELDS}
def issues(d):
    out=[]
    if not re.fullmatch(r'[0-9]{8}',d['ncm']):out.append('NCM inválido')
    if (d['cfop'],d['csosn']) not in (('5101','102'),('5102','102'),('5405','500')):out.append('CFOP/CSOSN não suportado')
    if d['origem'] not in tuple('012345678'):out.append('Origem inválida')
    if any(d[k] not in ('04','06','07','08','09','99') for k in ('pis','cofins')):out.append('CST não suportado')
    if (d['cest'] and not re.fullmatch(r'[0-9]{7}',d['cest'])) or (d['csosn']=='500' and not d['cest']):out.append('CEST inválido ou obrigatório')
    if d['gtin'] not in ('','SEM GTIN') and not wlg.gtin_valid(d['gtin']):out.append('GTIN informado não aceito; conferir embalagem/XML ou confirmar ausência de GTIN oficial.')
    issue=fiscal_checks.cest_issue(d['ncm'],d['cest'])
    if issue:out.append(issue)
    return out
def apply(c):
    records=list(c.execute("SELECT id,data FROM records WHERE kind='produtos'"))
    counts={}
    for _,raw in records:
        p=json.loads(raw);code=str(p.get('codigo',''));counts[code]=counts.get(code,0)+1
    changed=0
    for rid,raw in records:
        p=json.loads(raw);code=str(p.get('codigo',''));r=REV.get(code);ref=f.REVIEW.get(code)
        if not r or not ref or counts[code]!=1 or p.get(MARKER) or p.get('legacy_source')!='COMPANY' or str(p.get('legacy_id',''))!=ref['legacy_id'] or p.get('nome')!=ref['nome_original'] or r['nome']!=ref['nome']:continue
        if r['validacao_contador'].strip().lower()!='sim' or not r['evidencia_validacao'].strip():continue
        d=data(r);warnings=issues(d)
        p.update(d)
        p.update(fiscal_confirmado='' if warnings else 'sim', revisao_fiscal=('Pendência técnica: '+' | '.join(warnings)) if warnings else 'Conferência informada pelo administrador: '+r['evidencia_validacao'])
        p[MARKER]='1';p[f.MARKER]='1'
        c.execute("UPDATE records SET data=? WHERE id=? AND kind='produtos'",(json.dumps(p,ensure_ascii=False),rid));changed+=1
    return changed
def review():
    result={}
    for code,r in REV.items():
        old=dict(f.REVIEW[code]);d=data(r);warnings=issues(d)
        old.update(sugestoes=d,ncm_candidato=d['ncm'],pendencias=' | '.join(warnings) or 'Sem pendência nos testes de formato e cruzamentos pontuais. A confirmação foi informada pelo administrador.',status='Pendência técnica' if warnings else 'Conferência informada — formato aceito',perfil=r['evidencia_validacao'],observacao='Valores do CSV recebido, preservados sem reclassificação automática.')
        result[code]=old
    return result
