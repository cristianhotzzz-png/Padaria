import unittest,sqlite3,json
import fiscal_prefill as f
class TestPrefill(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:');self.c.execute('CREATE TABLE records(id INTEGER PRIMARY KEY,kind TEXT,data TEXT)')
    def add(self,code,**kw):
        r=f.REVIEW[code];p=dict(r['original'],codigo=code,nome=r['nome_original'],legacy_source='COMPANY',legacy_id=r['legacy_id'],preco='25.00',unidade='KG',codigo_barras='00113');p.update(kw)
        self.c.execute('INSERT INTO records(kind,data) VALUES(?,?)',('produtos',json.dumps(p)))
    def get(self):return json.loads(self.c.execute('SELECT data FROM records').fetchone()[0])
    def test_311(self):self.assertEqual(len(f.REVIEW),311)
    def test_cake(self):
        self.add('275');self.assertEqual(f.apply(self.c),1);p=self.get();self.assertEqual(p['ncm'],'19059090');self.assertEqual(p['cfop'],'5101');self.assertEqual(p['fiscal_confirmado'],'');self.assertEqual(p['preco'],'25.00');self.assertEqual(p['codigo_barras'],'00113');self.assertEqual(f.apply(self.c),0)
    def test_coke(self):
        self.add('47');f.apply(self.c);p=self.get();self.assertEqual((p['ncm'],p['cest'],p['csosn']),('22021000','0301001','500'));self.assertEqual(p['origem'],'')
    def test_preserve_manual(self):
        self.add('275',ncm='12345678');self.assertEqual(f.apply(self.c),0);self.assertEqual(self.get()['ncm'],'12345678')
    def test_preserve_reviewed(self):
        self.add('275',fiscal_confirmado='sim');self.assertEqual(f.apply(self.c),0)
    def test_ambiguous(self):
        self.add('306');f.apply(self.c);self.assertEqual(self.get()['ncm'],'');self.assertEqual(self.get()['cfop'],'')
    def test_other_identity(self):
        self.add('275',nome='Outro produto');self.assertEqual(f.apply(self.c),0)
if __name__=='__main__':unittest.main()
