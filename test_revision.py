import unittest,sqlite3,json
import fiscal_revision as rev
import fiscal_prefill as old
import fiscal_checks
class TestRevision(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(':memory:')
        self.c.execute('CREATE TABLE records(id INTEGER PRIMARY KEY,kind TEXT,data TEXT)')
        for code,r in old.REVIEW.items():
            p=dict(r['original'],codigo=code,nome=r['nome_original'],legacy_source='COMPANY',legacy_id=r['legacy_id'],preco='123.45',unidade='UN',codigo_barras='original')
            self.c.execute('INSERT INTO records(kind,data) VALUES(?,?)',('produtos',json.dumps(p)))
    def tearDown(self):self.c.close()
    def get(self,code):return next(json.loads(d) for d, in self.c.execute('SELECT data FROM records') if json.loads(d)['codigo']==code)
    def test_full(self):
        self.assertEqual(rev.apply(self.c),311)
        for code,r in rev.REV.items():
            p=self.get(code)
            for k,v in rev.data(r).items():self.assertEqual(p[k],v)
            self.assertEqual(p['preco'],'123.45')
            self.assertEqual(p['codigo_barras'],'original')
        self.assertEqual(rev.apply(self.c),0)
    def test_flags(self):
        rev.apply(self.c)
        self.assertEqual(self.get('275')['fiscal_confirmado'],'')
        self.assertEqual(self.get('47')['fiscal_confirmado'],'sim')
        self.assertEqual(sum(json.loads(d)['fiscal_confirmado']=='sim' for d, in self.c.execute('SELECT data FROM records')),115)
    def test_existing_manual_edit_preserved_after_migration(self):
        rev.apply(self.c); p=self.get('47');p['ncm']='22021000';p['preco']='17.00';p['gtin']='SEM GTIN'
        self.c.execute("UPDATE records SET data=? WHERE json_extract(data,'$.codigo')='47'",(json.dumps(p),))
        rev.apply(self.c);self.assertEqual(self.get('47'),p)
    def test_old_backup(self):
        old.apply(self.c)
        self.assertEqual(rev.apply(self.c),311)
    def test_cest_checks(self):
        self.assertTrue(fiscal_checks.cest_issue('19059090','1705100'))
        self.assertFalse(fiscal_checks.cest_issue('19052090','1705100'))
        self.assertTrue(fiscal_checks.cest_issue('17041000','2806200'))
