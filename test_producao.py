import unittest, wlg, fiscal_export
class ProductionTest(unittest.TestCase):
    def setUp(self):
        self.config=fiscal_export.company_defaults(dict(crt='1',regime_ibs='normal_sn',fiscal_confirmado='sim',serie='2',proximo_numero='10',serie_producao='1',proximo_numero_producao='20'))
        self.item=dict(name='PÃO TESTE',productId=1,qty='1',price='4.00',subtotal='4.00',unidade='UN',ncm='19059090',cfop='5101',csosn='102',origem='0',pis='99',cofins='99',fiscal_confirmado='sim')
        self.sale=dict(items=[self.item],total='4.00',payment='Pix')
    def test_environment(self):
        self.assertEqual(fiscal_export.numbering(self.config,2),(2,10))
        self.assertEqual(fiscal_export.numbering(self.config,1),(1,20))
        p=wlg.build(self.sale,self.config,1,20,'id',1)
        self.assertEqual(p['tipoAmbiente'],1); self.assertEqual(p['itens'][0]['xProd'],'PÃO TESTE'); self.assertNotIn('destinatario',p)
        p=wlg.build(self.sale,self.config,2,10,'id',2)
        self.assertIn('HOMOLOGACAO',p['itens'][0]['xProd']); self.assertEqual(p['tipoAmbiente'],2)
        self.assertRaises(wlg.FiscalError,wlg.build,self.sale,self.config,1,20,'id',0)
    def test_cpf(self):
        self.sale.update(consumidor_cpf='52998224725',consumidor_nome='Consumidor de teste unitário')
        self.assertEqual(wlg.build(self.sale,self.config,1,20,'id',1)['destinatario']['cpf'],'52998224725')
        self.assertRaises(wlg.FiscalError,wlg.build,self.sale,self.config,1,20,'id',2)
        self.sale['consumidor_cpf']=''; self.assertRaises(wlg.FiscalError,wlg.build,self.sale,self.config,1,20,'id',1)
    def test_pending(self):
        self.item['fiscal_confirmado']='';self.assertRaises(wlg.FiscalError,wlg.build,self.sale,self.config,1,20,'id',1)
        self.assertRaises(wlg.FiscalError,fiscal_export.numbering,{'serie':'1','proximo_numero':'1'},1)
    def test_payload_reject_invalid_series(self):
        self.assertRaises(wlg.FiscalError,wlg.build,self.sale,self.config,900,1,'id',1)
