"""Normalize Brazilian WhatsApp numbers; no network calls or message transmission."""
import re

def normalize_number(value):
    if value is None or value == '':
        return ''
    if not isinstance(value, str) or len(value)>40 or not re.fullmatch(r'[0-9+().\s-]+',value):
        raise ValueError('Informe o WhatsApp com DDD (10 ou 11 dígitos), opcionalmente +55.')
    digits=re.sub(r'[^0-9]','',value)
    if len(digits) in (10,11): digits='55'+digits
    if not re.fullmatch(r'55[1-9][0-9][2-9][0-9]{7,8}',digits):
        raise ValueError('WhatsApp inválido. Informe número brasileiro com DDD e, opcionalmente, +55.')
    return digits

def is_test(record):
    return record.get('homologacao') is True or str((record.get('wlg') or {}).get('ambiente',''))=='2' or str((record.get('exportacao_wlg') or {}).get('ambiente',''))=='2'

def check_environment(record, ambiente):
    if ambiente==2 and not is_test(record):
        raise ValueError('Crie um registro separado e marque Registro de teste (homologação). Não use uma venda real.')
    if ambiente==1 and is_test(record):
        raise ValueError('Registro de homologação não pode ser emitido em produção.')
