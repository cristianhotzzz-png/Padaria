import os, sqlite3, json, hmac
from flask import Flask, request, jsonify, render_template, session
from werkzeug.security import check_password_hash
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY',os.urandom(32))
DB=os.environ.get('DB_PATH','padaria.db')
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.execute('CREATE TABLE IF NOT EXISTS records (id INTEGER PRIMARY KEY, kind TEXT NOT NULL, data TEXT NOT NULL)')
@app.before_request
def guard():
 if request.path.startswith('/api/') and not session.get('ok'): return jsonify(error='Faça login'),401
@app.route('/')
def home(): return render_template('index.html')
@app.post('/login')
def login():
 p=os.environ.get('ADMIN_PASSWORD')
 if not p: return jsonify(error='Configure ADMIN_PASSWORD no servidor'),503
 if hmac.compare_digest(str(request.json.get('password','')),p): session['ok']=True; return jsonify(ok=True)
 return jsonify(error='Senha incorreta'),401
@app.post('/logout')
def logout(): session.clear(); return jsonify(ok=True)
KINDS={'clientes','fornecedores','produtos','vendas','notas','config'}
@app.route('/api/<kind>',methods=['GET','POST'])
def records(kind):
 if kind not in KINDS: return jsonify(error='Inválido'),404
 with db() as c:
  if request.method=='GET': return jsonify([dict(json.loads(r['data']),id=r['id']) for r in c.execute('SELECT * FROM records WHERE kind=? ORDER BY id DESC',(kind,))])
  d=request.json; d.pop('id',None)
  if kind in ('vendas','notas'):
   from decimal import Decimal, ROUND_HALF_UP
   from datetime import datetime, timezone
   try:
    items=d['items']; assert items
    total=Decimal(0)
    for i in items:
     q=Decimal(str(i['qty'])); assert q.is_finite() and q>0
     r=c.execute('SELECT data FROM records WHERE id=? AND kind="produtos"',(int(i['productId']),)).fetchone(); assert r
     p=json.loads(r['data']); price=Decimal(str(p['preco'])); assert price.is_finite() and price>=0
     subtotal=(q*price).quantize(Decimal('.01'),rounding=ROUND_HALF_UP); total+=subtotal
     i.update(name=p['nome'],price=str(price),subtotal=str(subtotal),ncm=p.get('ncm',''),cfop=p.get('cfop',''),csosn=p.get('csosn',''),unidade=p.get('unidade','UN'))
    d['total']=str(total); d['date']=datetime.now(timezone.utc).isoformat(); d['status']='Rascunho' if kind=='notas' else 'Registrada'
    if kind=='notas':
     r=c.execute('SELECT data FROM records WHERE id=? AND kind="clientes"',(int(d['clientId']),)).fetchone(); assert r; d['cliente']=json.loads(r['data'])
   except Exception: return jsonify(error='Confira cliente, produtos e quantidades'),400
  elif kind!='config' and not str(d.get('nome','')).strip(): return jsonify(error='Informe o nome'),400
  if kind=='config': c.execute('DELETE FROM records WHERE kind=?',(kind,))
  cur=c.execute('INSERT INTO records(kind,data) VALUES(?,?)',(kind,json.dumps(d,ensure_ascii=False))); return jsonify(id=cur.lastrowid,**d)
@app.route('/api/<kind>/<int:id>',methods=['PUT','DELETE'])
def edit(kind,id):
 if kind not in {'clientes','fornecedores','produtos'}: return jsonify(error='Operação indisponível'),400
 with db() as c:
  if request.method=='DELETE': c.execute('DELETE FROM records WHERE kind=? AND id=?',(kind,id))
  else:
   d=request.json; d.pop('id',None)
   if not str(d.get('nome','')).strip(): return jsonify(error='Informe o nome'),400
   c.execute('UPDATE records SET data=? WHERE kind=? AND id=?',(json.dumps(d,ensure_ascii=False),kind,id))
 return jsonify(ok=True)
if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT',8000)))
