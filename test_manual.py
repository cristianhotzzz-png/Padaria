import os, tempfile, unittest

class ManualFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.env={k:os.environ.get(k) for k in ('RENDER','DATABASE_URL','DB_PATH','ADMIN_PASSWORD','OPERATOR_PASSWORD','SECRET_KEY')}
        for k in ('RENDER','DATABASE_URL'): os.environ.pop(k,None)
        os.environ.update(DB_PATH=cls.tmp.name+'/test.db',ADMIN_PASSWORD='admin-test-only-01234',OPERATOR_PASSWORD='operator-test-only-01234',SECRET_KEY='a'*40)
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

    def test_external_channel(self):
        a=self.app.test_client()
        o=self.app.test_client()
        a.post('/login',json={'password':'admin-test-only-01234'})
        o.post('/login',json={'password':'operator-test-only-01234'})
        p=a.post('/api/produtos',json={'nome':'Teste','preco':'2.00'}).get_json()['id']
        c=o.post('/api/clientes',json={'nome':'Cliente teste'}).get_json()['id']
        payload={'items':[{'productId':p,'qty':1}],'clientId':c,'payment':'Pix','solicitar_nfce':True}
        for kind,model in [('vendas','65'),('notas','55')]:
            sale=o.post('/api/'+kind,json=payload).get_json()
            if model=='65': self.assertTrue(sale['solicitar_nfce'])
            path=kind+'/'+str(sale['id'])
            url='/api/'+path+'/situacao'
            self.assertEqual(o.post(url,json={'action':'portal'}).status_code,403)
            self.assertEqual(a.post(url,json={'action':'portal'}).status_code,200)
            self.assertEqual(a.post(url,json={'action':'portal'}).status_code,409)
            self.assertEqual(a.post('/api/wlg/'+path+'/emitir',json={'confirmado':True}).status_code,409)
            import fiscal_export
            key='412612'+fiscal_export.DEFAULTS['doc']+model+'0020000001231'+'12345678'
            dv=11-sum(int(d)*(2+i%8) for i,d in enumerate(key[::-1]))%11
            result=dict(action='concluir',numero='123',serie='2',chave=key+str(dv if dv<10 else 0))
            self.assertEqual(a.post(url,json=dict(result,numero='124')).status_code,400)
            self.assertEqual(a.post(url,json=result).status_code,200)
            self.assertEqual(a.post(url,json=result).status_code,409)
            self.assertEqual(a.post('/api/wlg/'+path+'/emitir',json={'confirmado':True}).status_code,409)
