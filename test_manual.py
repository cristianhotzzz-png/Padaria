import os, tempfile, unittest

class ManualFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.env={k:os.environ.get(k) for k in ('RENDER','DATABASE_URL','DB_PATH','ADMIN_PASSWORD','OPERATOR_PASSWORD','SECRET_KEY')}
        for k in ('RENDER','DATABASE_URL'): os.environ.pop(k,None)
        os.environ.update(DB_PATH=cls.tmp.name+'/test.db',ADMIN_PASSWORD='admin-test-only-01234',OPERATOR_PASSWORD='operator-test-only-01234',SECRET_KEY='a'*40)
        import sqlite3
        with sqlite3.connect(os.environ["DB_PATH"]) as c:
            c.execute("CREATE TABLE seed_metadata (id INTEGER PRIMARY KEY, pristine TEXT NOT NULL)")
            c.execute("INSERT INTO seed_metadata VALUES(1,?)",("",))
        from app import app
        cls.app=app; app.testing=True
    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()
        for k,v in cls.env.items():
            if v is None: os.environ.pop(k,None)
            else: os.environ[k]=v
    def test_workflow(self):
        a=self.app.test_client(); o=self.app.test_client()
        self.assertEqual(a.post('/login',json={'password':'admin-test-only-01234'}).status_code,200)
        self.assertEqual(o.post('/login',json={'password':'operator-test-only-01234'}).status_code,200)
        p=a.post('/api/produtos',json={'nome':'Café','preco':'6.00','ncm':'09012100'}).get_json()['id']
        c=o.post('/api/clientes',json={'nome':'Cliente teste','doc':'00000000000'}).get_json()['id']
        self.assertEqual(o.put(f'/api/clientes/{c}',json={'nome':'Alterado'}).status_code,403)
        payload={'items':[{'productId':p,'qty':3}],'clientId':c,'payment':'Pix','observacao':'Teste'}
        note=o.post('/api/notas',json=payload).get_json(); n=note['id']
        self.assertEqual(note['total'],'18.00'); self.assertEqual(note['manual_status'],'pendente')
        self.assertEqual(o.get('/api/notas').get_json()[0]['id'],n)
        self.assertEqual(o.post(f'/api/notas/{n}/situacao',json={'action':'concluir','numero':'1','serie':'1'}).status_code,403)
        self.assertEqual(a.post(f'/api/notas/{n}/situacao',json={'action':'concluir','numero':'1','serie':'1'}).status_code,200)
        self.assertEqual(a.get('/api/notas').get_json()[0]['manual_status'],'concluida')
        n2=o.post('/api/notas',json=payload).get_json()['id']
        self.assertEqual(a.post(f'/api/notas/{n2}/situacao',json={'action':'concluir','numero':'1','serie':'1'}).status_code,409)
        self.assertEqual(a.post(f'/api/notas/{n2}/situacao',json={'action':'cancelar'}).status_code,200)
        self.assertEqual(a.post(f'/api/notas/{n2}/situacao',json={'action':'reabrir'}).status_code,200)
        self.assertEqual(o.post('/api/vendas',json=payload).status_code,200)
        self.assertEqual(a.get('/api/backup').status_code,200)
        self.assertEqual(a.post(f'/api/fiscal/{n}/emitir',json={}).status_code,404)
