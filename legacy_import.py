"""Importação não destrutiva de cadastros COMPANY, sem dependências externas."""
import json, re, unicodedata
from decimal import Decimal, InvalidOperation

KINDS={'produtos','clientes','fornecedores'}
SOURCE='COMPANY'
FMT='padaria-santo-antonio-cadastros-legado'
PRODUCT_FIELDS=set('nome codigo preco unidade codigo_barras gtin ncm cfop csosn cest origem pis cofins ncm_produto_antigo ncm_cadastro_antigo preco_cadastro_antigo id_fornecedor_antigo revisao_fiscal'.split())
PERSON_FIELDS=set('nome doc ie telefone email endereco cep cidade uf logradouro numero bairro complemento fantasia ind_ie consumidor_final'.split())

def norm(v):
    return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',str(v or '')) if not unicodedata.combining(c)).casefold().split())

def digits(v):
    return re.sub(r'\D','',str(v or ''))

def validate(doc):
    if not isinstance(doc,dict) or doc.get('format')!=FMT or doc.get('version')!=1 or doc.get('source')!=SOURCE:
        raise ValueError('Formato de importação inválido.')
    rows=doc.get('records')
    if not isinstance(rows,list) or not 1<=len(rows)<=10000:
        raise ValueError('Quantidade de registros inválida.')
    ids=set()
    for r in rows:
        if not isinstance(r,dict) or set(r)!={'kind','legacy_id','data'}: raise ValueError('Registro inválido.')
        k=r['kind']; lid=r['legacy_id']; d=r['data']
        if not isinstance(k,str) or k not in KINDS or not isinstance(lid,str) or not re.fullmatch(r'[0-9]{1,18}',lid): raise ValueError('Identificador inválido.')
        if (k,lid) in ids: raise ValueError('Identificador repetido no arquivo.')
        ids.add((k,lid))
        if not isinstance(d,dict) or not set(d)<= (PRODUCT_FIELDS if k=='produtos' else PERSON_FIELDS) or any(not isinstance(v,str) or len(v)>3000 for v in d.values()) or not d.get('nome','').strip():
            raise ValueError('Campos de cadastro inválidos.')
        if k=='produtos':
            try: n=Decimal(d['preco'])
            except (InvalidOperation,KeyError): raise ValueError('Preço inválido.')
            if not n.is_finite() or n<0 or n>100000000 or n!=n.quantize(Decimal('.01')) or not d.get('codigo') or not d.get('unidade'): raise ValueError('Preço ou produto inválido.')
    return rows

def matching(k,a,b):
    if k=='produtos':
        ca={norm(a.get(f)) for f in ('codigo','codigo_barras','gtin')}-{''}
        cb={norm(b.get(f)) for f in ('codigo','codigo_barras','gtin')}-{''}
        return bool(ca&cb) or (norm(a.get('nome'))==norm(b.get('nome')) and (not norm(b.get('unidade')) or norm(a.get('unidade'))==norm(b.get('unidade'))))
    da,db=digits(a.get('doc')),digits(b.get('doc'))
    return bool(da and db and da==db) or (not (da and db) and norm(a.get('nome'))==norm(b.get('nome')))

def apply(c,doc,preview=False):
    rows=validate(doc)
    # Caller holds BEGIN IMMEDIATE. Compare against pre-existing manual records, not
    # distinct legacy rows in this same batch (which may legitimately share a CNPJ).
    c.execute('CREATE TABLE IF NOT EXISTS legacy_imports(kind TEXT NOT NULL, legacy_id TEXT NOT NULL, record_id INTEGER NOT NULL, PRIMARY KEY(kind,legacy_id))')
    existing={k:[] for k in KINDS}
    seen=set((r[0],r[1]) for r in c.execute('SELECT kind,legacy_id FROM legacy_imports'))
    for i,k,raw in c.execute("SELECT id,kind,data FROM records WHERE kind IN ('produtos','clientes','fornecedores')"):
        x=json.loads(raw)
        if x.get('legacy_source')==SOURCE and x.get('legacy_id'):
            seen.add((k,str(x['legacy_id'])))
        else:
            existing[k].append((i,x))
    report={'inserted':{k:0 for k in sorted(KINDS)},'already_imported':0,'conflicts':[],'preview':preview}
    for r in rows:
        k,lid,d=r['kind'],r['legacy_id'],r['data']
        if (k,lid) in seen:
            report['already_imported']+=1; continue
        matches=[i for i,x in existing[k] if matching(k,d,x)]
        if matches:
            report['conflicts'].append(dict(kind=k,legacy_id=lid,nome=d['nome'],existing_ids=matches))
            continue
        report['inserted'][k]+=1
        if not preview:
            payload=dict(d,legacy_source=SOURCE,legacy_id=lid)
            cur=c.execute('INSERT INTO records(kind,data) VALUES(?,?)',(k,json.dumps(payload,ensure_ascii=False)))
            c.execute('INSERT INTO legacy_imports(kind,legacy_id,record_id) VALUES(?,?,?)',(k,lid,cur.lastrowid))
        seen.add((k,lid))
    return report
