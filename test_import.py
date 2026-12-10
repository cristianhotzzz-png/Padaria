import sqlite3, unittest, json
import legacy_import as m

def document():
    return {"format":m.FMT,"version":1,"source":"COMPANY","records":[
        {"kind":"produtos","legacy_id":"1","data":{"nome":"Pão","codigo":"1","preco":"5.00","unidade":"UN"}},
        {"kind":"clientes","legacy_id":"2","data":{"nome":"Cliente","doc":""}},
        {"kind":"fornecedores","legacy_id":"3","data":{"nome":"Fornecedor","doc":""}}]}
class ImportTest(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE records(id INTEGER PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL)")
    def run_import(self,d,preview=False):
        with self.c:
            self.c.execute("BEGIN IMMEDIATE")
            return m.apply(self.c,d,preview)
    def test_preview_and_reimport(self):
        self.assertEqual(sum(self.run_import(document(),True)["inserted"].values()),3)
        self.assertEqual(self.c.execute("SELECT count(*) FROM records").fetchone()[0],0)
        self.assertEqual(sum(self.run_import(document())["inserted"].values()),3)
        self.assertEqual(self.run_import(document())["already_imported"],3)
    def test_conflict(self):
        with self.c:
            self.c.execute("INSERT INTO records(kind,data) VALUES(?,?)",("produtos",json.dumps({"nome":"Pão","codigo":"1","preco":"8.00","unidade":"UN"})))
        r=self.run_import(document())
        self.assertEqual(len(r["conflicts"]),1)
        self.assertEqual(json.loads(self.c.execute("SELECT data FROM records WHERE id=1").fetchone()[0])["preco"],"8.00")
    def test_invalid_atomic(self):
        d=document();d["records"][2]["data"]["nome"]=""
        with self.assertRaises(ValueError): self.run_import(d)
        self.assertEqual(self.c.execute("SELECT count(*) FROM records").fetchone()[0],0)
if __name__=="__main__": unittest.main()
