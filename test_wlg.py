import unittest,wlg
class WLGTest(unittest.TestCase):
 def test_payload(self):
  config=dict(nome='TESTE',doc='24440319000104',ie='1234567890',logradouro='Rua teste',numero='1',bairro='Centro',cidade='Reserva',uf='PR',cep='84320000',codigo_municipio='4121703',crt='1',regime_ibs='normal_sn',fiscal_confirmado='sim')
  item=dict(name='Teste',productId=1,qty='0.500',price='20.00',subtotal='10.00',unidade='KG',ncm='19059090',cfop='5101',csosn='102',origem='0',pis='07',cofins='07',fiscal_confirmado='sim')
  sale=dict(items=[item],total='10.00',payment='Dinheiro',recebido='20.00',troco='10.00')
  p=wlg.build(sale,config,2,10,'empresa-teste'); self.assertEqual(p['tipoAmbiente'],2); self.assertEqual(p['ide']['modelo'],65); self.assertEqual(p['pagamento']['vTroco'],10); self.assertEqual(p['itens'][0]['qCom'],.5)
  item.update(pis='99',cofins='99')
  p=wlg.build(sale,config,2,10,'empresa-teste')
  self.assertEqual(p['itens'][0]['imposto']['pis'],dict(cst='99',vbc=0,pPis=0,vPis=0))
  self.assertEqual(p['itens'][0]['imposto']['cofins'],dict(cst='99',vbc=0,pCofins=0,vCofins=0))
  self.assertEqual(p['totais']['vpis'],0); self.assertEqual(p['totais']['vcofins'],0)
  item['pis']='01'; self.assertRaises(wlg.FiscalError,wlg.build,sale,config,2,10,'empresa-teste')
  item['pis']='99'; item['fiscal_confirmado']=''; self.assertRaises(wlg.FiscalError,wlg.build,sale,config,2,10,'empresa-teste')
 def test_cpf(self):
  self.assertTrue(wlg.cpf_valid('52998224725')); self.assertFalse(wlg.cpf_valid('00000000000'))
