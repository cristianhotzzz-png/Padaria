import unittest
from whatsapp import normalize_number,is_test,check_environment

class WhatsappAndEnvironmentTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(normalize_number(''),'')
    def test_mobile(self):
        self.assertEqual(normalize_number('(42) 99999-9999'),'5542999999999')
    def test_landline(self):
        self.assertEqual(normalize_number('42 3276-1111'),'554232761111')
    def test_country_code(self):
        self.assertEqual(normalize_number('+55 (42) 99999-9999'),'5542999999999')
    def test_invalid(self):
        for n in ('999999999','abc5542999999999','+1 202 555 1234','55429999999999999',12345,'42000000000','  '):
            with self.subTest(n=n),self.assertRaises(ValueError):normalize_number(n)
    def test_legacy(self):
        self.assertTrue(is_test({'wlg':{'ambiente':2}}))
        self.assertTrue(is_test({'exportacao_wlg':{'ambiente':'2'}}))
        self.assertFalse(is_test({'wlg':{'ambiente':1}}))
    def test_no_cross_environment(self):
        check_environment({'homologacao':True},2)
        check_environment({},1)
        for record,amb in (({},2),({'homologacao':True},1),({'wlg':{'ambiente':2}},1)):
            with self.subTest(record=record,amb=amb),self.assertRaises(ValueError):check_environment(record,amb)
