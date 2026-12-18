import os, unittest, tempfile, base64
from unittest.mock import patch
from datetime import datetime, timezone, timedelta
from cryptography import x509
from cryptography.x509.oid import NameOID
from sefaz import *
import wlg, test_nfe55
class PR(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
    b=test_nfe55.NFe55();b.setUp();b.client['cliente_teste']='sim';self.b=b
    k=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'TESTE:'+b.config['doc'])])
    now=datetime.now(timezone.utc)
    c=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(1).not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=1)).sign(k,hashes.SHA256())
    path=Path(self.tmp.name)/'test.pfx'
    path.write_bytes(pkcs12.serialize_key_and_certificates(None,k,c,None,ser.BestAvailableEncryption(b'teste')))
    env=patch.dict(os.environ,SEFAZ_PFX_PATH=str(path),SEFAZ_PFX_PASSWORD='teste',RT_NOME='Contato Teste',RT_EMAIL='teste@example.org',RT_CNPJ=b.config['doc'],RT_FONE='42999999999',RT_ID_CSRT='01',RT_CSRT='x'*20)
    env.start();self.addCleanup(env.stop)
    self.k,self.c,self.ctx=identity(b.config['doc'])
 def check(self,m):
    b=self.b
    if m==65:b.sale.pop('cliente')
    p=wlg.build(b.sale,b.config,1,2,'PR',2,m)
    ch,x=create(p,self.k,self.c)
    r=E.fromstring(x.encode());self.assertEqual(len(ch),44)
    self.assertEqual(sha(E.tostring(r[0],method='c14n')),r.findtext('.//{'+D+'}DigestValue'))
    self.c.public_key().verify(base64.b64decode(r[-1][1].text),E.tostring(r[-1][0],method='c14n'),padding.PKCS1v15(),hashes.SHA1())
 def test_55(self):self.check(55)
 def test_65(self):self.check(65)
 def test_timeout(self):
    import json,sqlite3
    dbfile=self.tmp.name+'/db'
    with sqlite3.connect(dbfile) as c:
        c.execute('create table seed_metadata(id integer primary key,pristine text)')
        c.execute("insert into seed_metadata values(1,'')")
    with patch.dict(os.environ,ADMIN_PASSWORD='testing-temporary',DB_PATH=dbfile):
        import app
        with patch.object(app,'DB_PATH',dbfile):
            app.init_db()
            a=app.app.test_client()
            with a.session_transaction() as sess:sess['role']='admin'
            b=self.b
            a.post('/api/config',json=b.config)
            b.sale.update(homologacao=True,manual_status='pendente')
            with app.db() as c:
                c.execute("insert into records values(888,'notas',?)",(json.dumps(b.sale),))
            url='/api/pr/notas/888/emitir'
            d=dict(serie='2',numero='3',confirmado=True)
            with patch('sefaz.call',side_effect=TimeoutError) as send:
                r=a.post(url,json=d)
                self.assertEqual(r.status_code,502,r.data)
                self.assertEqual(a.post(url,json=d).status_code,409)
                self.assertEqual(send.call_count,1)
            self.assertEqual(a.get('/api/config').json[0]['proximo_numero_nfe'],'4')
            self.assertNotIn('xml',a.get('/api/notas').json[0]['pr'])
 def test_protocol(self):
    b=self.b
    key,x=create(b.build(2),self.k,self.c)
    r=root('retEnviNFe');fields(r,tpAmb=2,cStat=104)
    info=add(add(r,'protNFe',versao='4.00'),'infProt')
    fields(info,tpAmb=2,chNFe=key,nProt='1'*15,digVal=E.fromstring(x.encode()).findtext('.//{'+D+'}DigestValue'),cStat=100,xMotivo='Teste')
    f=dict(xml=x,chave=key)
    self.assertIn('processado',interpret(r,f))
    info.find(N+'tpAmb').text='1'
    with self.assertRaises(Error):interpret(r,f)
 def test_network(self):
    with patch('sefaz.http.client.HTTPSConnection') as conn:
        resp=conn.return_value.getresponse.return_value
        resp.status=200
        resp.read.return_value=f'<s><retConsStatServ xmlns="{NS}"><tpAmb>2</tpAmb><cStat>107</cStat><xMotivo>Teste</xMotivo></retConsStatServ></s>'.encode()
        for m,kind in [(55,'nfe'),(65,'nfce')]:
            self.assertEqual(call(self.ctx,m,'status')['status'],'107')
            self.assertEqual(conn.call_args.args[0],f'homologacao.{kind}.sefa.pr.gov.br')
            self.assertIn(b'<tpAmb>2</tpAmb>',conn.return_value.request.call_args.args[2])
