import os, json, hmac, sqlite3, time, threading, secrets
import legacy_import
import seed_catalog
from pathlib import Path
import wlg
import whatsapp
import fiscal_export
import fiscal_prefill
import fiscal_batch
import fiscal_revision
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from flask import Flask, request, jsonify, render_template, session, send_file
from io import BytesIO

app = Flask(__name__)
PRODUCTION = bool(os.getenv('RENDER'))
ADMIN = os.getenv('ADMIN_PASSWORD', '')
OPERATOR = os.getenv('OPERATOR_PASSWORD', '')
if len(ADMIN) < 8:
    raise RuntimeError('Configure ADMIN_PASSWORD com pelo menos 8 caracteres no servidor.')
if OPERATOR and (OPERATOR == ADMIN or len(OPERATOR) < 8):
    raise RuntimeError('OPERATOR_PASSWORD deve ter 8+ caracteres e ser diferente da senha administrativa.')
# One Gunicorn worker; sessions expire on a restart, no external secret required.
app.secret_key = secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SECURE=PRODUCTION,
                  SESSION_COOKIE_SAMESITE='Strict', PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
                  MAX_CONTENT_LENGTH=16*1024*1024)
KINDS = {'clientes','fornecedores','produtos','vendas','notas','config'}
TABLE = 'records'
DB_PATH = os.path.abspath(os.getenv('DB_PATH') or 'padaria.db')
PERSISTENT = PRODUCTION and os.path.ismount('/var/data') and os.path.commonpath([DB_PATH, '/var/data']) == '/var/data'
if PRODUCTION and not PERSISTENT:
    print('AVISO: SQLite sem disco persistente confirmado. Use apenas para testes e exporte backups.', flush=True)

@contextmanager
def db():
    c = sqlite3.connect(DB_PATH, timeout=15)
    c.row_factory = sqlite3.Row
    try:
        with c: yield c
    finally: c.close()

def run(c, sql, args=()):
    return c.execute(sql, args)

def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.execute('CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL)')
        c.execute('CREATE INDEX IF NOT EXISTS records_kind_idx ON records(kind)')
        c.execute('BEGIN IMMEDIATE')
        result=seed_catalog.initialize(c,os.getenv('CADASTROS_SEED_KEY',''),Path(__file__).with_name('cadastros_iniciais.enc'))
        if result: print('Cadastros iniciais:',result['inserted'],flush=True)
        was_pristine=seed_catalog.pristine(c)
        changed=fiscal_revision.apply(c)
        if was_pristine and changed:
            c.execute('UPDATE seed_metadata SET pristine=? WHERE id=1',(seed_catalog.fingerprint(c),))
        if changed: print('Revisão fiscal V9.0 aplicada:',changed,flush=True)
init_db()

def err(msg, status=400): return jsonify(error=msg), status

def body():
    d=request.get_json(silent=True)
    return d if isinstance(d, dict) else None

def unpack(r): return dict(json.loads(r['data']), id=r['id'])

@app.before_request
def guard():
    if request.method in ('POST','PUT','DELETE'):
        if request.headers.get('Sec-Fetch-Site') == 'cross-site': return err('Origem inválida',403)
        if request.method != 'DELETE' and not request.is_json: return err('JSON obrigatório',415)
    if request.path.startswith('/api/') and session.get('role') not in ('admin','operator'):
        return err('Faça login',401)

@app.after_request
def headers(r):
    r.headers['Cache-Control']='no-store'
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['X-Frame-Options']='DENY'
    r.headers['Referrer-Policy']='no-referrer'
    if PRODUCTION: r.headers['Strict-Transport-Security']='max-age=31536000'
    return r

@app.get('/')
def home(): return render_template('index.html')

attempts=[]
lock=threading.Lock()
@app.post('/login')
def login():
    d=body()
    if d is None: return err('Dados inválidos')
    if not ADMIN: return err('Configure ADMIN_PASSWORD no servidor',503)
    p=d.get('password','')
    if not isinstance(p,str) or len(p)>512: return err('Senha inválida')
    with lock:
        now=time.monotonic()
        attempts[:]=[t for t in attempts if now-t<60]
        if len(attempts)>=15: return err('Muitas tentativas. Tente em um minuto.',429)
        attempts.append(now)
    role='admin' if hmac.compare_digest(p.encode(),ADMIN.encode()) else ('operator' if OPERATOR and hmac.compare_digest(p.encode(),OPERATOR.encode()) else None)
    if not role: return err('Senha incorreta',401)
    session.clear(); session.permanent=True; session['role']=role
    return jsonify(ok=True,role=role)

@app.post('/logout')
def logout(): session.clear(); return jsonify(ok=True)

@app.get('/api/session')
def status(): return jsonify(role=session['role'],database='sqlite-persistent' if PERSISTENT else 'sqlite-render-temporary' if PRODUCTION else 'sqlite-local',version='9.2-fiscal-whatsapp',wlg_ambiente=os.getenv('WLG_AMBIENTE','2'))

PAYMENTS={'Pix','Dinheiro','Cartão de crédito','Cartão de débito','A prazo'}

def decimal(v):
    n=Decimal(str(v))
    if not n.is_finite() or n<0 or n>Decimal('100000000'): raise ValueError()
    return n

def lookup(c, kind, id):
    r=run(c,f'SELECT data FROM {TABLE} WHERE id=? AND kind=?',(int(id),kind)).fetchone()
    if not r: raise ValueError()
    return json.loads(r['data'])

def clean_fields(d):
    if any(not isinstance(k,str) or not isinstance(v,(str,int,float)) or len(str(v))>3000 for k,v in d.items()): raise ValueError()
    if not str(d.get('nome','')).strip(): raise ValueError()
    return d

@app.route('/api/<kind>',methods=['GET','POST'])
def records(kind):
    if kind not in KINDS: return err('Inválido',404)
    if session['role']=='operator' and (kind not in {'clientes','produtos','vendas','notas','config'} or request.method=='POST' and kind not in {'clientes','vendas','notas'}): return err('Acesso restrito',403)
    with db() as c:
        if request.method=='GET':
            rows=[unpack(r) for r in run(c,f'SELECT * FROM {TABLE} WHERE kind=? ORDER BY id DESC',(kind,))]
            if kind=='config': return jsonify([fiscal_export.company_defaults(rows[0] if rows else {})])
            return jsonify(rows)
        d=body()
        if d is None: return err('Dados inválidos')
        d.pop('id',None)
        d.pop('legacy_source',None); d.pop('legacy_id',None)
        try:
            if kind in ('vendas','notas'):
                is_test=d.get('homologacao',False)
                if type(is_test) is not bool: return err('Indicador de homologação inválido')
                if is_test and os.getenv('WLG_AMBIENTE','2')!='2': return err('Registros de teste somente em homologação.')
                try: phone=whatsapp.normalize_number(d.get('whatsapp',''))
                except ValueError as e: return err(str(e))
                items=d['items']
                obs=d.get('observacao','')
                if not isinstance(obs,str) or len(obs)>1000: raise ValueError()
                if not isinstance(items,list) or not 1<=len(items)<=500: raise ValueError()
                if d.get('payment') not in PAYMENTS: raise ValueError()
                result=[]; total=Decimal(0)
                for i in items:
                    q=decimal(i['qty'])
                    if q<=0 or q!=q.quantize(Decimal('.001')): raise ValueError()
                    pid=int(i['productId']); p=lookup(c,'produtos',pid); price=decimal(p['preco'])
                    subtotal=(q*price).quantize(Decimal('.01'),rounding=ROUND_HALF_UP); total+=subtotal
                    result.append(dict(productId=pid,qty=str(q),name=p['nome'],price=str(price),subtotal=str(subtotal),**{k:p.get(k,'') for k in ('ncm','cfop','csosn','cest','origem','unidade','pis','cofins','codigo','gtin','fiscal_confirmado')}))
                client=d.get('clientId') or ''
                received=None
                if kind=='vendas' and d['payment']=='Dinheiro' and d.get('recebido') not in (None,''):
                    received=decimal(d['recebido'])
                    if received!=received.quantize(Decimal('.01')) or received<total:
                        return err('Valor recebido deve cobrir o total e ter até duas casas decimais.')
                nome=str(d.get('consumidor_nome','')).strip(); cpf=wlg.digits(d.get('consumidor_cpf',''))
                if len(nome)>120 or (cpf and not wlg.cpf_valid(cpf)): return err('Nome ou CPF do consumidor inválido')
                d=dict(items=result,clientId=str(client),payment=d['payment'],total=str(total),date=datetime.now(timezone.utc).isoformat(),status='Pendente de emissão' if kind=='notas' else 'Registrada',whatsapp=phone,homologacao=is_test)
                if kind=='vendas': d.update(consumidor_nome=nome,consumidor_cpf=cpf)
                if received is not None: d.update(recebido=str(received),troco=str(received-total))
                if kind=='notas': d.update(observacao=obs.strip(),manual_status='pendente',solicitado_por=session['role'])
                if client: d['cliente']=lookup(c,'clientes',client)
                elif kind=='notas': raise ValueError()
                if is_test:
                    if kind=='notas' and str(d['cliente'].get('cliente_teste','')).lower()!='sim': return err('Escolha um cliente de teste fictício para homologação.')
                    if kind=='vendas' and (client or nome or cpf): return err('NFC-e de teste: use consumidor não identificado.')
                elif client and str(d['cliente'].get('cliente_teste','')).lower()=='sim': return err('Cliente de teste não pode ser usado em registro real.')
            else:
                clean_fields(d)
                if kind=='produtos': d['preco']=str(decimal(d['preco']).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
        except (ValueError, KeyError, TypeError, InvalidOperation, OverflowError): return err('Confira os campos, cliente, produtos e quantidades')
        if kind=='config':
            for sk,nk in [fiscal_export.numbering_keys(a,m) for a in (1,2) for m in (55,65)]:
                serie=str(d.get(sk,'')).strip(); numero=str(d.get(nk,'')).strip()
                if serie and (not serie.isascii() or not serie.isdigit() or len(serie)>3 or not 1<=int(serie)<=889): return err('Série fiscal inválida. Utilize uma série disponível de 1 a 889.')
                if numero and (not numero.isascii() or not numero.isdigit() or len(numero)>9 or not 1<=int(numero)<=999999999): return err('Próximo número fiscal inválido.')
                d[sk]=str(int(serie)) if serie else ''; d[nk]=str(int(numero)) if numero else ''
            run(c,f'DELETE FROM {TABLE} WHERE kind=?',(kind,))
        r=run(c,f'INSERT INTO {TABLE}(kind,data) VALUES(?,?) RETURNING id',(kind,json.dumps(d,ensure_ascii=False))).fetchone()
        return jsonify(id=r['id'],**d)

@app.route('/api/<kind>/<int:id>',methods=['PUT','DELETE'])
def edit(kind,id):
    if session['role']!='admin': return err('Acesso restrito',403)
    if kind not in {'clientes','fornecedores','produtos'}: return err('Operação indisponível')
    with db() as c:
        if request.method=='DELETE': r=run(c,f'DELETE FROM {TABLE} WHERE kind=? AND id=?',(kind,id))
        else:
            d=body()
            if d is None: return err('Dados inválidos')
            d.pop('id',None)
            d.pop('legacy_source',None); d.pop('legacy_id',None)
            try:
                clean_fields(d)
                if kind=='produtos': d['preco']=str(decimal(d['preco']).quantize(Decimal('.01'),rounding=ROUND_HALF_UP))
            except (ValueError, KeyError, TypeError, InvalidOperation): return err('Confira os campos')
            old=run(c,f'SELECT data FROM {TABLE} WHERE kind=? AND id=?',(kind,id)).fetchone()
            if old:
                previous=json.loads(old['data'])
                if previous.get('legacy_source')=='COMPANY':
                    d=dict(previous,**d)
                    d['legacy_source']=previous['legacy_source']; d['legacy_id']=previous['legacy_id']
            r=run(c,f'UPDATE {TABLE} SET data=? WHERE kind=? AND id=?',(json.dumps(d,ensure_ascii=False),kind,id))
        if r.rowcount==0: return err('Cadastro não encontrado',404)
    return jsonify(ok=True)

@app.post('/api/whatsapp/<kind>/<int:id>')
def save_whatsapp(kind,id):
    if kind not in ('vendas','notas'): return err('Registro inválido',404)
    try: phone=whatsapp.normalize_number((body() or {}).get('whatsapp',''))
    except ValueError as e: return err(str(e))
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        try: record=lookup(c,kind,id)
        except (ValueError,TypeError): return err('Registro não encontrado',404)
        record['whatsapp']=phone
        c.execute('UPDATE records SET data=? WHERE kind=? AND id=?',(json.dumps(record,ensure_ascii=False),kind,id))
    return jsonify(whatsapp=phone)

@app.get('/api/backup')
def backup():
    if session['role']!='admin': return err('Acesso restrito',403)
    with db() as c:
        rows=[dict(kind=r['kind'],id=r['id'],data=json.loads(r['data'])) for r in c.execute(f'SELECT * FROM {TABLE} ORDER BY id')]
    doc=dict(format='padaria-santo-antonio-backup',version=1,records=rows)
    return send_file(BytesIO(json.dumps(doc,ensure_ascii=False).encode()),mimetype='application/json',as_attachment=True,download_name='padaria-backup-'+datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')+'.json')

@app.post('/api/restore')
def restore():
    if session['role']!='admin': return err('Acesso restrito',403)
    d=body(); rows=d.get('records') if d else None
    if not d or d.get('format')!='padaria-santo-antonio-backup' or d.get('version')!=1 or not isinstance(rows,list): return err('Backup inválido')
    ids=set()
    try:
        for r in rows:
            if type(r['id']) is not int or not 0<r['id']<2**53 or r['id'] in ids or r['kind'] not in KINDS or not isinstance(r['data'],dict) or 'id' in r['data']: raise ValueError()
            ids.add(r['id'])
            v=r['data']
            if r['kind'] in {'vendas','notas'}:
                if not isinstance(v['items'],list) or not v['items']: raise ValueError()
                decimal(v['total']); datetime.fromisoformat(v['date'])
                for i in v['items']: decimal(i['qty']); decimal(i['price']); decimal(i['subtotal']); str(i['name'])
                if r['kind']=='notas' and not isinstance(v['cliente'],dict): raise ValueError()
            else: clean_fields(v)
    except (ValueError, KeyError, TypeError, InvalidOperation, OverflowError): return err('Backup contém registros inválidos')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute(f'SELECT 1 FROM {TABLE} LIMIT 1').fetchone():
            if not seed_catalog.pristine(c): return err('Restauração permitida apenas em banco vazio ou com cadastros iniciais intactos; nenhum dado foi alterado.',409)
            seed_catalog.clear_pristine(c)
        for r in rows: run(c,f'INSERT INTO {TABLE}(id,kind,data) VALUES(?,?,?)',(r['id'],r['kind'],json.dumps(r['data'],ensure_ascii=False)))
        fiscal_revision.apply(c)
    return jsonify(ok=True,count=len(rows))

# Manual queue only: no external fiscal API or transmission.
@app.post('/api/notas/<int:id>/situacao')
def note_status(id):
    if session['role']!='admin': return err('Acesso restrito',403)
    d=body() or {}; action=d.get('action')
    if action not in ('concluir','reabrir','cancelar'): return err('Operação inválida')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        r=run(c,f"SELECT data FROM {TABLE} WHERE kind='notas' AND id=?",(id,)).fetchone()
        if not r: return err('Solicitação não encontrada',404)
        n=json.loads(r['data']); old=n.get('manual_status','pendente')
        if n.get('wlg'):return err('Nota vinculada à API WLG. Consulte o status fiscal antes de qualquer ação externa.',409)
        if action=='concluir' and whatsapp.is_test(n): return err('Registro de teste não pode ser marcado como emissão real.',409)
        if action in ('cancelar','reabrir') and n.get('exportacao_wlg'):return err('Solicitação com JSON reservado: confira o documento na WLG antes de qualquer cancelamento.',409)
        if action=='reabrir':
            if old!='cancelada': return err('Somente solicitações canceladas podem ser reabertas.',409)
            n.update(manual_status='pendente',status='Pendente de emissão')
        elif action=='cancelar':
            if old!='pendente': return err('Somente solicitações pendentes podem ser canceladas.',409)
            n.update(manual_status='cancelada',status='Solicitação cancelada')
        else:
            if old!='pendente': return err('Solicitação não está pendente.',409)
            numero=str(d.get('numero','')).strip(); serie=str(d.get('serie','')).strip(); chave=str(d.get('chave','')).strip()
            if not numero.isascii() or not numero.isdigit() or not 1<=int(numero)<=999999999 or len(numero)>9 or not serie.isascii() or not serie.isdigit() or not 0<=int(serie)<=999 or len(serie)>3: return err('Informe número e série da NF-e emitida.')
            if chave and (len(chave)!=44 or not chave.isascii() or not chave.isdigit()): return err('A chave deve conter 44 dígitos.')
            reserved=n.get('exportacao_wlg') or {}
            if reserved and (reserved.get('ambiente')!=1 or str(reserved.get('numero'))!=str(int(numero)) or str(reserved.get('serie'))!=str(int(serie)) or not chave):return err('Confira o XML autorizado em produção e informe a mesma numeração reservada e chave oficial.',409)
            # Serialize completions to avoid recording one NF-e twice.
            for other in run(c,f"SELECT id,data FROM {TABLE} WHERE kind='notas' AND id<>?",(id,)):
                o=json.loads(other['data']); f=o.get('emissao_manual',{})
                if o.get('manual_status')=='concluida' and ((f.get('numero')==str(int(numero)) and f.get('serie')==str(int(serie))) or (chave and f.get('chave')==chave)): return err('NF-e já registrada em outra solicitação.',409)
            n.update(manual_status='concluida',status='Emissão informada',emissao_manual=dict(numero=str(int(numero)),serie=str(int(serie)),chave=chave,registrado_em=datetime.now(timezone.utc).isoformat()))
        n.setdefault('historico_manual',[]).append(dict(action=action,date=datetime.now(timezone.utc).isoformat(),role='admin'))
        run(c,f"UPDATE {TABLE} SET data=? WHERE kind='notas' AND id=?",(json.dumps(n,ensure_ascii=False),id))
    return jsonify(ok=True)


@app.post('/api/importar-cadastros')
def import_legacy():
    if session['role']!='admin': return err('Acesso restrito',403)
    d=body()
    if not d or type(d.get('preview')) is not bool: return err('Informe modo de conferência ou importação.')
    try:
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            result=legacy_import.apply(c,d.get('document'),preview=d['preview'])
            if not d['preview']: fiscal_revision.apply(c)
        return jsonify(result)
    except ValueError as e: return err(str(e))
    except sqlite3.Error: return err('Falha no banco; nenhuma importação parcial foi gravada.',503)

# Homologation only. Store reservation before network I/O; never automatically retry.
@app.post('/api/wlg/testar')
def wlg_test():
    if session['role']!='admin': return err('Acesso restrito',403)
    try:
        rows=wlg.request('/empresas')
        target=os.getenv('WLG_EMPRESA_ID','')
        if not isinstance(rows,list) or not any(x.get('empresaId')==target for x in rows): return err('Empresa não encontrada na credencial WLG',409)
        return jsonify(ok=True)
    except wlg.FiscalError as e: return err(str(e),502)

@app.post('/api/wlg/<int:id>/emitir')
@app.post('/api/wlg/<kind>/<int:id>/emitir')
def wlg_emit(id,kind='vendas'):
    return export_wlg(id,kind,direct=True)

@app.get('/api/revisao-fiscal')
def fiscal_review():
    if session['role']!='admin':return err('Acesso restrito',403)
    return jsonify(fiscal_revision.review())

@app.post('/api/revisao-fiscal/importar')
def review_import():
    if session['role']!='admin':return err('Acesso restrito',403)
    d=body() or {}
    if type(d.get('preview')) is not bool:return err('Informe conferência ou importação.')
    if not d['preview'] and d.get('confirmado') is not True:return err('Confirme a revisão efetiva pelo contador.')
    try:
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            result=fiscal_batch.apply(c,d.get('csv'),d['preview'])
        return jsonify(result)
    except fiscal_batch.ReviewError as e:return err(str(e))

@app.get('/api/revisao-fiscal/pendencias')
def fiscal_pending_csv():
    if session['role']!='admin':return err('Acesso restrito',403)
    return send_file(Path(__file__).with_name('PENDENCIAS_IMPORTACAO.csv'),mimetype='text/csv',as_attachment=True,download_name='pendencias-importacao.csv')

@app.get('/api/revisao-fiscal/csv')
def fiscal_review_csv():
    if session['role']!='admin':return err('Acesso restrito',403)
    return send_file(Path(__file__).with_name('REVISAO_PRODUTOS.csv'),mimetype='text/csv',as_attachment=True,download_name='revisao-fiscal-produtos.csv')

@app.get('/api/exportacao/<kind>/<int:id>/xml')
def export_xml(kind,id):
    if session['role']!='admin':return err('Acesso restrito',403)
    if kind not in ('vendas','notas'):return err('Registro inválido',404)
    try:
        with db() as c:
            sale=lookup(c,kind,id)
            row=c.execute("SELECT data FROM records WHERE kind='config' ORDER BY id DESC LIMIT 1").fetchone()
            config=fiscal_export.company_defaults(json.loads(row['data']) if row else {})
        content=fiscal_export.draft_xml(sale,config,id,kind)
        return send_file(BytesIO(content),mimetype='application/xml',as_attachment=True,download_name=f'REGISTRO-SEM-VALOR-FISCAL-{kind}-{id}.xml')
    except (ValueError,KeyError,TypeError):return err('Registro não encontrado ou inválido',404)

@app.post('/api/exportacao/<int:id>/wlg')
@app.post('/api/exportacao/<kind>/<int:id>/wlg')
def export_wlg(id,kind='vendas',direct=False):
    if kind not in ('vendas','notas'):return err('Tipo inválido',404)
    modelo=55 if kind=='notas' else 65
    if session['role']!='admin':return err('Acesso restrito',403)
    raw_env=os.getenv('WLG_AMBIENTE','2')
    if raw_env not in ('1','2'):return err('WLG_AMBIENTE deve ser 1 (produção) ou 2 (homologação).',403)
    ambiente=int(raw_env); d=body() or {}
    if str(d.get('ambiente',''))!=raw_env:return err('Ambiente fiscal mudou ou não foi confirmado. Atualize a página antes de emitir.',409)
    if d.get('confirmado') is not True:return err('Confira a numeração no ambiente correto da WLG.')
    if ambiente==1 and (d.get('producao_confirmada') is not True or d.get('venda_real') is not True or d.get('guarda_externa') is not True):return err('Produção: confirme credenciamento, CSC, tributação, venda real e guarda externa dos documentos e numeração.',403)
    try:
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            sale=lookup(c,kind,id)
            try: whatsapp.check_environment(sale,ambiente)
            except ValueError as e: return err(str(e),409)
            if kind=='notas' and sale.get('manual_status')!='pendente':return err('Somente solicitações pendentes podem ser exportadas.',409)
            if sale.get('wlg'):return err('Já há tentativa de emissão nesta venda. Consulte a WLG; não exporte para novo envio.',409)
            if sale.get('exportacao_wlg'):
                if direct:return err('JSON já reservado anteriormente. Pode ter sido enviado externamente; não retransmita. Confira no portal WLG.',409)
                payload=sale['exportacao_wlg']['payload']
                if payload.get('tipoAmbiente')!=ambiente or payload.get('ide',{}).get('modelo')!=modelo:return err('Esta venda já tem exportação reservada em outro ambiente. Não converta ou reenvie a venda.',409)
                if str(payload['ide']['serie'])!=str(d.get('serie')) or str(payload['ide']['numero'])!=str(d.get('numero')):return err('A numeração exibida mudou. Abra novamente a exportação.',409)
            else:
                row=c.execute("SELECT id,data FROM records WHERE kind='config' ORDER BY id DESC LIMIT 1").fetchone()
                if not row:return err('Salve a configuração fiscal antes de exportar.')
                config=fiscal_export.company_defaults(json.loads(row['data']))
                serie,numero=fiscal_export.numbering(config,ambiente,modelo)
                if str(serie)!=str(d.get('serie')) or str(numero)!=str(d.get('numero')):return err('A numeração exibida mudou. Abra novamente a exportação e confira na WLG.',409)
                for rec in c.execute("SELECT data FROM records WHERE kind=?",(kind,)):
                    other=json.loads(rec['data'])
                    if modelo==55 and ambiente==1 and other.get('manual_status')=='concluida':
                        f=other.get('emissao_manual') or {}
                        if str(f.get('serie'))==str(serie) and str(f.get('numero'))==str(numero):return err('Numeração já registrada em NF-e manual. Confira a WLG.',409)
                    for f in (other.get('wlg') or {},other.get('exportacao_wlg') or {}):
                        if str(f.get('ambiente',(f.get('payload') or {}).get('tipoAmbiente',2)))==str(ambiente) and str(f.get('serie'))==str(serie) and str(f.get('numero'))==str(numero):return err('Numeração já reservada neste banco. Confira a WLG.',409)
                payload=wlg.build(sale,config,serie,numero,os.getenv('WLG_EMPRESA_ID'),ambiente,modelo)
                sale['exportacao_wlg']=dict(ambiente=ambiente,modelo=modelo,serie=serie,numero=numero,payload=payload,status='RESERVADO PARA ENVIO DIRETO' if direct else 'EXPORTADO — NÃO TRANSMITIDO PELO SISTEMA')
                if direct:
                    sale['wlg']=dict(ambiente=ambiente,modelo=modelo,serie=serie,numero=numero,status='ENVIO RESERVADO — NÃO REPETIR',mensagem='Resultado pendente. Confira na WLG se houver interrupção.')
                c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(sale,ensure_ascii=False),id))
                config[fiscal_export.numbering_keys(ambiente,modelo)[1]]=str(numero+1) if numero<999999999 else ''
                c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(config,ensure_ascii=False),row['id']))
        if direct:
            return transmit_reserved(kind,id,payload)
        return send_file(BytesIO(json.dumps(payload,ensure_ascii=False,indent=2).encode()),mimetype='application/json',as_attachment=True,download_name=f'WLG-{modelo}-{"PRODUCAO" if ambiente==1 else "HOMOLOGACAO"}-{id}.json')
    except wlg.FiscalError as e:return err(str(e))
    except (ValueError,KeyError,TypeError):return err('Confira os dados da venda e da numeração.')

def save_wlg(kind,id,update):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        sale=lookup(c,kind,id); f=sale['wlg']; f.update(update)
        if 'status' in update and 'mensagem' not in update:f['mensagem']=''
        if kind=='notas' and f.get('ambiente')==1 and fiscal_authorized(f):
            sale.update(manual_status='concluida',status='NF-e autorizada pela WLG')
        c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(sale,ensure_ascii=False),id))
        return f

def fiscal_authorized(f):
    return str(f.get('cStat'))=='100' and bool(f.get('protocolo')) and bool(fiscal_key(f))

def fiscal_key(f):
    chave=str(f.get('chave',''))
    if len(chave)!=44 or not chave.isascii() or not chave.isdigit():return ''
    try:
        if chave[20:22]!=str(f.get('modelo',65)).zfill(2) or int(chave[22:25])!=int(f.get('serie',-1)) or int(chave[25:34])!=int(f.get('numero',-1)):return ''
    except (TypeError,ValueError):return ''
    return chave

def transmit_reserved(kind,id,payload):
    # Reservation is committed before the POST. Never retry automatically, even after a timeout.
    try:
        r=wlg.request('/nfe','POST',payload)
        update=wlg.operation_fields(r,require_id=True)
        return jsonify(save_wlg(kind,id,update))
    except (wlg.FiscalError,ValueError,TypeError,KeyError) as e:
        msg=str(e) if isinstance(e,wlg.FiscalError) else 'Resposta não reconhecida da WLG.'
        save_wlg(kind,id,dict(status='RESULTADO INCERTO — NÃO REENVIAR',mensagem=msg+' Consulte a WLG pela série e número reservados.'))
        return err(msg+' Envio reservado. Não repita; confira na WLG.',502)

@app.post('/api/wlg/<int:id>/consultar')
@app.post('/api/wlg/<kind>/<int:id>/consultar')
def wlg_consult(id,kind='vendas'):
    if session['role']!='admin':return err('Acesso restrito',403)
    if kind not in ('vendas','notas'):return err('Tipo inválido',404)
    try:
        with db() as c: sale=lookup(c,kind,id)
        f=sale.get('wlg',{}); op=f.get('operationId')
        import uuid
        uuid.UUID(op or '')
        r=wlg.request('/operacoes/'+op)
        return jsonify(save_wlg(kind,id,wlg.operation_fields(r)))
    except wlg.FiscalError as e:return err(str(e),502)
    except (ValueError,KeyError,TypeError):return err('Operação não encontrada; consulte o portal WLG.')

@app.get('/api/wlg/<int:id>/<arquivo>')
@app.get('/api/wlg/<kind>/<int:id>/<arquivo>')
def wlg_download(id,arquivo,kind='vendas'):
    if session['role']!='admin':return err('Acesso restrito',403)
    if kind not in ('vendas','notas') or arquivo not in ('danfe','xml'):return err('Arquivo inválido',404)
    try:
        with db() as c:
            sale=lookup(c,kind,id); f=sale.get('wlg',{})
        chave=fiscal_key(f)
        if not fiscal_authorized(f):return err('Aguardando autorização fiscal confirmada',409)
        # Validate the returned official XML against the reserved environment and document.
        xml=wlg.request('/nfe/'+chave+'/xml',binary=True)
        wlg.validate_xml(xml,chave,int(f.get('ambiente',2)),str(f.get('protocolo')))
        content=xml if arquivo=='xml' else wlg.request('/nfe/'+chave+'/danfe',binary=True)
        if arquivo=='danfe' and not content.startswith(b'%PDF'):return err('WLG não retornou PDF',502)
        prefix='producao' if f.get('ambiente')==1 else 'homologacao'
        return send_file(BytesIO(content),mimetype='application/pdf' if arquivo=='danfe' else 'application/xml',as_attachment=arquivo=='xml',download_name=prefix+'-'+chave+('.pdf' if arquivo=='danfe' else '.xml'))
    except wlg.FiscalError as e:return err(str(e),502)
    except (ValueError,TypeError):return err('Documento não encontrado ou inválido',404)

@app.errorhandler(413)
def too_big(e): return err('Arquivo excede 16 MB',413)

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.getenv('PORT',8000)))
