import unittest, fiscal_export, wlg
from xml.etree import ElementTree as ET
class ExportTest(unittest.TestCase):
 def test_defaults(self):
  d=fiscal_export.company_defaults({'nome':'Padaria Santo Antonio','ie':'','serie':'900','regime_ibs':'','fiscal_confirmado':''})
  self.assertEqual(d['nome'],'MARILZA PIEKARZ KUHN'); self.assertEqual(d['ie'],'9071789940');self.assertEqual(d['codigo_municipio'],'4121703')
  self.assertEqual(d['regime_ibs'],'');self.assertEqual(d['fiscal_confirmado'],'');self.assertRaises(wlg.FiscalError,fiscal_export.numbering,d)
  self.assertEqual(fiscal_export.numbering({'serie':'1','proximo_numero':'2'}),(1,2))
 def test_draft(self):
  s={'items':[{'name':'PÃO & BOLO <teste>','qty':'1','price':'4','subtotal':'4','codigo':'320'}],'total':'4','payment':'Pix','consumidor_nome':'A & B'}
  x=ET.fromstring(fiscal_export.draft_xml(s,fiscal_export.company_defaults({}),1,'vendas'))
  self.assertEqual(x.tag,'RegistroInternoPadaria');self.assertEqual(x.attrib['valorFiscal'],'nao');self.assertEqual(x.findtext('Itens/Item/name'),'PÃO & BOLO <teste>');self.assertIsNone(x.find('protNFe'))
 def test_review(self):
  self.assertEqual(len(fiscal_export.REVIEW),311);self.assertEqual(fiscal_export.REVIEW['320']['ncm_candidato'],'19059090');self.assertEqual(fiscal_export.REVIEW['29']['ncm_candidato'],'22030000')
  self.assertTrue(all('PENDENTE' in v['status'] for v in fiscal_export.REVIEW.values()))
 def test_gtin(self):
  self.assertFalse(wlg.gtin_valid('7000000003202'));self.assertFalse(wlg.gtin_valid('7894900010016'));self.assertTrue(wlg.gtin_valid('7894900010015'))
