"""NF-e modelo 55: apenas homologação; sem credenciais no código."""
import os, re, json, base64, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone, timedelta
from decimal import Decimal
BASE='https://homologacao.focusnfe.com.br'
class FiscalError(Exception): pass
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None

def digits(v): return re.sub(r'\D','',str(v or ''))
def required(d,k,label):
    v=str(d.get(k,'')).strip()
    if not v: raise FiscalError('Preencha '+label)
    return v

def payload(note, company):
    client=note.get('cliente',{})
    if company.get('uf','').upper()!='PR' or client.get('uf','').upper()!='PR': raise FiscalError('Este piloto aceita somente vendas internas no Paraná.')
    if client.get('ind_ie')!='9' or client.get('consumidor_final')!='1': raise FiscalError('Piloto: cliente não contribuinte e consumidor final (confirme no cadastro).')
    if note.get('payment')!='Dinheiro': raise FiscalError('Primeiro piloto aceita apenas dinheiro; demais meios fiscais serão validados posteriormente.')
    out=dict(natureza_operacao='Venda de mercadoria',data_emissao=datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec='seconds'),tipo_documento=1,local_destino=1,finalidade_emissao=1,consumidor_final=1,presenca_comprador=1,modalidade_frete=9,regime_tributario_emitente=1,indicador_inscricao_estadual_destinatario=9,nome_destinatario='NF-E EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL')
    for d,suffix in [(company,'emitente'),(client,'destinatario')]:
        doc=digits(d.get('doc')); cep=digits(d.get('cep'))
        if len(doc) not in ([14] if suffix=='emitente' else [11,14]): raise FiscalError('Documento inválido: '+suffix)
        if len(cep)!=8: raise FiscalError('CEP inválido: '+suffix)
        out[('cnpj' if len(doc)==14 else 'cpf')+'_'+suffix]=doc
        out['cep_'+suffix]=cep
        for field,tag in [('logradouro','logradouro'),('numero','numero'),('bairro','bairro'),('cidade','municipio'),('uf','uf')]: out[tag+'_'+suffix]=required(d,field,field+' '+suffix)
    out['nome_emitente']=required(company,'nome','razão social')
    out['inscricao_estadual_emitente']=digits(required(company,'ie','IE do emitente'))
    if not out['inscricao_estadual_emitente']: raise FiscalError('IE do emitente inválida')
    out['items']=[]
    for n,i in enumerate(note['items'],1):
        if i.get('cfop') not in ('5101','5102') or i.get('csosn')!='102': raise FiscalError('Piloto limitado a CFOP 5101/5102 e CSOSN 102; confirme com a contabilidade. Produto: '+i['name'])
        if i.get('pis') not in ('04','06','07','08','09','49') or i.get('cofins') not in ('04','06','07','08','09','49'): raise FiscalError('Informe CST de PIS/COFINS compatível com o piloto, conforme contador: '+i['name'])
        ncm=digits(i.get('ncm')); origem=str(i.get('origem','')); unit=required(i,'unidade','unidade do produto')
        if len(ncm)!=8 or origem not in tuple('012345678') or len(unit)>6: raise FiscalError('NCM, origem ou unidade inválida: '+i['name'])
        q,p,t=map(Decimal,(i['qty'],i['price'],i['subtotal']))
        if not all(v.is_finite() and v>0 for v in (q,p,t)): raise FiscalError('Valor inválido')
        item=dict(numero_item=n,codigo_produto=str(i.get('codigo') or i['productId']),descricao=i['name'],codigo_ncm=ncm,cfop=i['cfop'],unidade_comercial=unit,quantidade_comercial=str(q),valor_unitario_comercial=str(p),valor_bruto=str(t),icms_origem=origem,icms_situacao_tributaria=i['csosn'],pis_situacao_tributaria=i['pis'],cofins_situacao_tributaria=i['cofins'])
        for tax in ('pis','cofins'):
            if i[tax]=='49': item.update({tax+'_base_calculo':'0.00',tax+'_aliquota_porcentual':'0.00',tax+'_valor':'0.00'})
        if i.get('cest'): 
            if len(digits(i['cest']))!=7: raise FiscalError('CEST inválido')
            item['cest']=digits(i['cest'])
        if i.get('gtin'):
            gtin=digits(i['gtin'])
            if len(gtin) not in (8,12,13,14): raise FiscalError('GTIN inválido')
            item['codigo_barras_comercial']=gtin; item['codigo_barras_tributavel']=gtin
        out['items'].append(item)
    out['formas_pagamento']=[dict(indicador_pagamento=0,forma_pagamento='01',valor_pagamento=str(note['total']))]
    return out

def request_focus(method,path,data=None,document=False):
    token=os.getenv('FOCUS_NFE_TOKEN_HOMOLOG','').strip()
    if not token: raise FiscalError('Configure FOCUS_NFE_TOKEN_HOMOLOG no Render.')
    if not path.startswith('/') or path.startswith('//') or '\\' in path: raise FiscalError('Caminho inválido')
    headers={'Authorization':'Basic '+base64.b64encode((token+':').encode()).decode(),'Accept':'application/json' if not document else '*/*'}
    raw=None if data is None else json.dumps(data,ensure_ascii=False).encode()
    if raw is not None: headers['Content-Type']='application/json'
    req=urllib.request.Request(BASE+path,data=raw,headers=headers,method=method)
    try:
        with urllib.request.build_opener(NoRedirect()).open(req,timeout=25) as r:
            content=r.read(16*1024*1024+1)
            if len(content)>16*1024*1024: raise FiscalError('Resposta excedeu limite')
            return content if document else json.loads(content)
    except urllib.error.HTTPError as e:
        if document: raise FiscalError('Arquivo indisponível no provedor') from None
        try: result=json.loads(e.read(65536))
        except Exception: result={}
        return dict(result if isinstance(result,dict) else {},http_status=e.code)
    except (OSError,ValueError): raise FiscalError('Comunicação inconclusiva. Consulte a mesma referência; não crie outra nota.') from None

def document_path(v):
    u=urllib.parse.urlsplit(str(v or ''))
    if u.scheme or u.netloc or u.query or u.fragment or not u.path.startswith('/arquivos/') or '..' in urllib.parse.unquote(u.path) or '\\' in urllib.parse.unquote(u.path): raise FiscalError('Caminho de documento inválido')
    return u.path
