"""Read-only interchange XML and prefilled public company identity. No simulated fiscal XML."""
import json,re
from pathlib import Path
from xml.etree import ElementTree as ET
import wlg
import whatsapp

DEFAULTS=dict(nome='MARILZA PIEKARZ KUHN',doc='24440319000104',ie='9071789940',endereco='Avenida Coronel Rogerio Borba, 1297 - Centro',cidade='Reserva',uf='PR',cep='84320000',codigo_municipio='4121703',logradouro='Avenida Coronel Rogerio Borba',numero='1297',bairro='Centro')
REVIEW=json.loads(Path(__file__).with_name('revisao_produtos.json').read_text(encoding='utf-8'))
def company_defaults(config):
    d=dict(config)
    # Fill missing public identity only; never infer tax attestations or fiscal numbering.
    for k,v in DEFAULTS.items():
        if not str(d.get(k,'')).strip() or (k=='nome' and str(d.get(k,'')).strip().casefold()=='padaria santo antonio'):d[k]=v
    # CRT 1 is a suggested default from the registered Simples Nacional;
    # the existing explicit accountant confirmation is still required.
    if not str(d.get('crt','')).strip() and str(d.get('fiscal_confirmado','')).lower()!='sim':d['crt']='1'
    return d

def numbering_keys(ambiente,modelo=65):
    if ambiente not in (1,2) or modelo not in (55,65):raise wlg.FiscalError('Ambiente ou modelo inválido.')
    suffix=('_nfe' if modelo==55 else '')+('_producao' if ambiente==1 else '')
    return 'serie'+suffix,'proximo_numero'+suffix

def numbering(config,ambiente=2,modelo=65):
    if ambiente not in (1,2):raise wlg.FiscalError('Ambiente inválido.')
    a,b=(str(config.get(k,'')) for k in numbering_keys(ambiente,modelo))
    if not re.fullmatch('[0-9]{1,3}',a) or not 1<=int(a)<=889:raise wlg.FiscalError('Configure uma série disponível no ambiente selecionado entre 1 e 889. Não use 900.')
    if not re.fullmatch('[0-9]{1,9}',b) or not 1<=int(b)<=999999999:raise wlg.FiscalError('Configure o próximo número disponível em homologação.')
    return int(a),int(b)

def draft_xml(sale,config,id,kind):
    # Deliberately distinct from SEFAZ NFe/nfeProc. No key, protocol, signature or fiscal claims.
    root=ET.Element('RegistroInternoPadaria',versao='1',tipo=kind,valorFiscal='nao',status='NAO_AUTORIZADO')
    def add(parent,tag,value):
        ET.SubElement(parent,tag).text=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(value if value is not None else ''))
    add(root,'Aviso','Registro interno para conferência e digitação. Não é XML NF-e/NFC-e. Não importar como nota fiscal. A WLG recebe JSON na API.')
    if whatsapp.is_test(sale):add(root,'Ambiente','HOMOLOGACAO — TESTE SEM VALOR FISCAL')
    add(root,'Registro',id);add(root,'Data',sale.get('date'))
    emp=ET.SubElement(root,'Empresa')
    for k,v in DEFAULTS.items():add(emp,k,config.get(k,v))
    for k in ('crt','regime_ibs','fiscal_confirmado'):add(emp,k,config.get(k,''))
    consumer=ET.SubElement(root,'Consumidor');cl=sale.get('cliente') or {}
    add(consumer,'Nome',sale.get('consumidor_nome') or cl.get('nome',''));add(consumer,'Documento',sale.get('consumidor_cpf') or cl.get('doc',''))
    if kind=='notas':
        for k in ('ie','logradouro','numero','bairro','cidade','uf','cep','email','telefone'):add(consumer,k,cl.get(k,''))
    items=ET.SubElement(root,'Itens')
    for i in sale['items']:
        el=ET.SubElement(items,'Item')
        for k in ('codigo','name','unidade','qty','price','subtotal','ncm','cfop','csosn','cest','origem','pis','cofins','gtin','fiscal_confirmado'):add(el,k,i.get(k,''))
        ref=REVIEW.get(str(i.get('codigo','')),{});add(el,'NCM_Candidato_Nao_Validado',ref.get('ncm_candidato',''));add(el,'Pendencias',ref.get('pendencias',''))
    for k in ('total','payment','recebido','troco','observacao'):add(root,k,sale.get(k,''))
    ET.indent(root,space='  ')
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)
