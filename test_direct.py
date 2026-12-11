import unittest, wlg
class DirectResponseTests(unittest.TestCase):
    def test_async(self):
        op='6f1e61b8-1111-4222-8333-123456789012'
        self.assertEqual(wlg.operation_fields({'operationId':op,'status':'PROCESSANDO'},True),{'operationId':op,'status':'PROCESSANDO'})
    def test_no_operation(self):
        with self.assertRaises(wlg.FiscalError):wlg.operation_fields({'status':'PROCESSANDO'},True)
    def test_aliases(self):
        self.assertEqual(wlg.operation_fields({'status':'ERRO','motivoErro':'Rejeição'})['mensagem'],'Rejeição')
        self.assertEqual(wlg.operation_fields({'status':'SUCCESSO','chaveNfe':'1'*44})['chave'],'1'*44)
    def test_xml_environment(self):
        key='1'*44
        xml=f'<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe"><NFe><infNFe Id="NFe{key}"><ide><tpAmb>1</tpAmb></ide></infNFe></NFe><protNFe><infProt><chNFe>{key}</chNFe><tpAmb>1</tpAmb><cStat>100</cStat><nProt>123</nProt></infProt></protNFe></nfeProc>'.encode()
        wlg.validate_xml(xml,key,1,'123')
        with self.assertRaises(wlg.FiscalError):wlg.validate_xml(xml,key,2,'123')
        with self.assertRaises(wlg.FiscalError):wlg.validate_xml(xml,key,1,'456')
        with self.assertRaises(wlg.FiscalError):wlg.validate_xml(b'<foo/>',key,1,'123')
