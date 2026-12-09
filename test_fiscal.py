import unittest
import fiscal

class FiscalTests(unittest.TestCase):
    def setUp(self):
        address=dict(uf='PR',cep='84000000',logradouro='Rua Teste',numero='1',bairro='Centro',cidade='Ponta Grossa')
        self.company=dict(address,doc='12345678000199',ie='1234567890',nome='Emitente teste')
        self.note=dict(cliente=dict(address,doc='12345678901',ind_ie='9',consumidor_final='1'),payment='Dinheiro',total='5.00',items=[dict(productId=1,name='Produto de teste',cfop='5102',csosn='102',pis='49',cofins='49',ncm='19059090',origem='0',unidade='UN',qty='1',price='5.00',subtotal='5.00')])
    def test_payload(self):
        p=fiscal.payload(self.note,self.company)
        self.assertEqual(p['tipo_documento'],1)
        self.assertEqual(p['regime_tributario_emitente'],1)
        self.assertEqual(p['items'][0]['pis_valor'],'0.00')
        self.assertEqual(p['formas_pagamento'][0]['valor_pagamento'],'5.00')
        self.assertIn('HOMOLOGACAO',p['nome_destinatario'])
    def test_restrict_cfop(self):
        self.note['items'][0]['cfop']='6102'
        with self.assertRaises(fiscal.FiscalError): fiscal.payload(self.note,self.company)
    def test_restrict_payment(self):
        self.note['payment']='Pix'
        with self.assertRaises(fiscal.FiscalError): fiscal.payload(self.note,self.company)
    def test_document_path(self):
        self.assertEqual(fiscal.document_path('/arquivos/teste.pdf'),'/arquivos/teste.pdf')
        for p in ['https://evil.test/file','//evil.test/file','/arquivos/%2e%2e/test','/v2/nfe']:
            with self.assertRaises(fiscal.FiscalError): fiscal.document_path(p)
if __name__=='__main__': unittest.main()
