import unittest
import wlg,fiscal_export

class NFe55(unittest.TestCase):
 def setUp(self):
  self.config=fiscal_export.company_defaults(dict(crt='1',regime_ibs='normal_sn',fiscal_confirmado='sim',serie_producao='1',proximo_numero_producao='7',serie_nfe_producao='1',proximo_numero_nfe_producao='42',serie_nfe='2',proximo_numero_nfe='3'))
  self.client=dict(nome='DESTINATÁRIO FICTÍCIO DE TESTE UNITÁRIO',doc='52998224725',consumidor_final='1',uf='PR',logradouro='Rua fictícia',numero='1',bairro='Centro',cidade='Reserva',codigo_municipio='4121703',cep='84320000',ind_ie='9')
  self.item=dict(name='PRODUTO TESTE',productId=1,qty='2',price='4.00',subtotal='8.00',unidade='UN',ncm='19059090',cfop='5101',csosn='102',origem='0',pis='99',cofins='99',fiscal_confirmado='sim')
  self.sale=dict(cliente=self.client,items=[self.item],total='8.00',payment='Pix')
 def build(self,amb=1):return wlg.build(self.sale,self.config,1,42,'empresa-teste',amb,55)
 def test_model_and_numbering(self):
  p=self.build();self.assertEqual(p['ide']['modelo'],55);self.assertEqual(p['ide']['tpImp'],1);self.assertEqual(p['destinatario']['cpf'],'52998224725');self.assertEqual(p['totais']['vnf'],8);self.assertEqual(fiscal_export.numbering(self.config,1,55),(1,42));self.assertEqual(fiscal_export.numbering(self.config,1,65),(1,7));self.assertEqual(fiscal_export.numbering(self.config,2,55),(2,3))
 def test_cnpj(self):
  self.client['doc']='11222333000181';self.assertEqual(self.build()['destinatario']['cnpj'],'11222333000181');self.client['doc']='11222333000180';self.assertRaises(wlg.FiscalError,self.build)
 def test_st(self):
  self.item.update(cfop='5405',csosn='500',cest='0301001',ncm='22021000',pis='06',cofins='06');p=self.build();self.assertEqual(p['itens'][0]['imposto']['icms']['cst'],'500');self.assertEqual(p['itens'][0]['imposto']['pis']['cst'],'06');self.item['cest']='';self.assertRaises(wlg.FiscalError,self.build)
 def test_recipient_blocks(self):
  self.client['consumidor_final']='0';self.assertRaises(wlg.FiscalError,self.build);self.client['consumidor_final']='1';self.client['uf']='SC';self.assertRaises(wlg.FiscalError,self.build);self.client['uf']='PR';self.client['codigo_municipio']='';self.assertRaises(wlg.FiscalError,self.build)
 def test_homologation(self):
  self.assertRaises(wlg.FiscalError,self.build,2);self.client['cliente_teste']='sim';self.assertIn('HOMOLOGACAO',self.build(2)['destinatario']['xNome']);self.assertRaises(wlg.FiscalError,self.build)
 def test_total(self):
  self.sale['total']='7.00';self.assertRaises(wlg.FiscalError,self.build)
 def test_pending(self):
  self.item['fiscal_confirmado']='';self.assertRaises(wlg.FiscalError,self.build)
