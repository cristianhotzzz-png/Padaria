import unittest,sqlite3,json,csv,io
import fiscal_prefill as f
import fiscal_batch as b
class TestBatch(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.c.execute('CREATE TABLE records(id INTEGER PRIMARY KEY,kind TEXT,data TEXT)');r=f.REVIEW['275'];p=dict(r['original'],codigo='275',nome=r['nome_original'],legacy_source='COMPANY',legacy_id=r['legacy_id'],preco='25.00');self.c.execute('INSERT INTO records VALUES(1,?,?)',('produtos',json.dumps(p)))
    def tearDown(self):self.c.close()
    def csv(self,approved='sim',evidence='Conferência teste',ncm='19059090'):
        r=f.REVIEW['275'];d=dict(codigo='275',nome=r['nome'],validacao_contador=approved,evidencia_validacao=evidence,**{k+'_proposto':v for k,v in r['sugestoes'].items()});d['ncm_proposto']=ncm;s=io.StringIO();w=csv.DictWriter(s,fieldnames=list(d),delimiter=';');w.writeheader();w.writerow(d);return s.getvalue()
    def get(self):return json.loads(self.c.execute('SELECT data FROM records').fetchone()[0])
    def test_pending(self):self.assertEqual(b.apply(self.c,self.csv('PENDENTE'),False)['aprovados'],0);self.assertNotIn('fiscal_confirmado',self.get())
    def test_preview_apply(self):self.assertEqual(b.apply(self.c,self.csv())['aprovados'],1);self.assertNotIn('fiscal_confirmado',self.get());b.apply(self.c,self.csv(),False);self.assertEqual(self.get()['fiscal_confirmado'],'sim');self.assertEqual(self.get()['preco'],'25.00')
    def test_no_evidence(self):
        with self.assertRaises(b.ReviewError):b.apply(self.c,self.csv(evidence=''),False)
        self.assertNotIn('fiscal_confirmado',self.get())
    def test_invalid(self):
        with self.assertRaises(b.ReviewError):b.apply(self.c,self.csv(ncm='0'),False)
        self.assertNotIn('fiscal_confirmado',self.get())
