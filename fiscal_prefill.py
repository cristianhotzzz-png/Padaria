"""Versioned, non-destructive draft classification migration. Never attests taxes."""
import json
from pathlib import Path

REVIEW=json.loads(Path(__file__).with_name('revisao_produtos.json').read_text(encoding='utf-8'))
FIELDS=('ncm','cfop','csosn','cest','origem','pis','cofins','gtin')
MARKER='fiscal_prefill_v89'

def apply(c):
    count=0
    for rid,raw in list(c.execute("SELECT id,data FROM records WHERE kind='produtos'")):
        p=json.loads(raw);ref=REVIEW.get(str(p.get('codigo','')))
        if not ref or p.get('legacy_source')!='COMPANY' or str(p.get('legacy_id',''))!=ref['legacy_id'] or p.get('nome')!=ref['nome_original'] or p.get(MARKER):continue
        if str(p.get('fiscal_confirmado','')).strip().lower()=='sim':continue
        # Treat any tax-field difference as a manual review; preserve the entire profile.
        if any(str(p.get(k,'')).strip()!=ref['original'][k] for k in FIELDS):continue
        p.update(ref['sugestoes']);p['fiscal_confirmado']='';p['revisao_fiscal']='Rascunho V8.9 — não validado. '+ref['perfil'];p[MARKER]='1'
        c.execute("UPDATE records SET data=? WHERE id=? AND kind='produtos'",(json.dumps(p,ensure_ascii=False),rid));count+=1
    return count
