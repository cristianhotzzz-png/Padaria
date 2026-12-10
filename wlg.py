"""WLG Fiscal API: manual payload export in either environment. No automatic emission."""
import os,json,urllib.request,urllib.error,re,time,threading
from decimal import Decimal
BASE='https://fiscal.wlgsistemas.com.br/api/v1'
lock=threading.Lock(); token=None; expiry=0
class FiscalError(Exception): pass

def request(path,method='GET',payload=None,auth=True,binary=False):
    headers={'Accept':'*/*' if binary else 'application/json'}
    if auth: headers['Authorization']='Bearer '+get_token()
    if payload is not None: headers['Content-Type']='application/json'
    req=urllib.request.Request(BASE+path,data=None if payload is None else json.dumps(payload).encode(),headers=headers,method=method)
    try:
        with urllib.request.urlopen(req,timeout=25) as r:
            raw=r.read(16*1024*1024+1)
            if len(raw)>16*1024*1024: raise FiscalError('Resposta excede limite')
            return raw if binary else json.loads(raw)
    except urllib.error.HTTPError as e: raise FiscalError(f'WLG retornou HTTP {e.code}. Consulte o portal antes de repetir emissão.') from None
    except (OSError,ValueError): raise FiscalError('Falha na comunicação WLG. Não repita o envio sem conferir o portal.') from None

def get_token():
    global token,expiry
    with lock:
        if token and time.monotonic()<expiry: return token
        a,b=os.getenv('WLG_CLIENT_ID'),os.getenv('WLG_CLIENT_SECRET')
        if not a or not b: raise FiscalError('Configure as credenciais WLG no Render.')
        r=request('/auth/token','POST',{'clientId':a,'clientSecret':b},auth=False)
        if not isinstance(r,dict) or not r.get('accessToken'): raise FiscalError('Token WLG ausente.')
        token=r['accessToken']; expiry=time.monotonic()+max(0,int(r.get('expiresIn',3600))-60); return token

def digits(s): return re.sub(r'[^0-9]','',str(s or ''))
def cpf_valid(s):
    s=digits(s)
    if len(s)!=11 or len(set(s))==1:return False
    return all(((sum(int(s[j])*(n+1-j) for j in range(n))*10)%11)%10==int(s[n]) for n in (9,10))
def gtin_valid(s):
    return (len(s) in (8,12,13,14) and s.isascii() and s.isdigit() and len(set(s))>1 and not s.startswith(('700000','000000','224440')) and (sum(int(c)*(3 if j%2==0 else 1) for j,c in enumerate(reversed(s[:-1])))+int(s[-1]))%10==0)
def build(sale,config,serie,numero,empresa,ambiente=2):
    if type(ambiente) is not int or ambiente not in (1,2): raise FiscalError('Ambiente fiscal inválido.')
    if not 1<=serie<=889 or not 1<=numero<=999999999: raise FiscalError('Série ou número fiscal inválido.')
    if not empresa: raise FiscalError('Configure WLG_EMPRESA_ID.')
    if str(config.get('fiscal_confirmado','')).lower()!='sim': raise FiscalError('Confirme os dados fiscais com o contador e preencha fiscal confirmado = sim.')
    required=['nome','doc','ie','logradouro','numero','bairro','cidade','uf','cep','codigo_municipio']
    if any(not str(config.get(k,'')).strip() for k in required): raise FiscalError('Complete os dados fiscais da empresa em Configurações.')
    if config['uf'].upper()!='PR' or len(digits(config['doc']))!=14 or len(digits(config['cep']))!=8 or len(digits(config['codigo_municipio']))!=7: raise FiscalError('Confira CNPJ, CEP, município IBGE e UF PR.')
    if str(config.get('crt',''))!='1' or str(config.get('regime_ibs',''))!='normal_sn': raise FiscalError('Exportação limitada ao CRT 1 sem opção pelo regime regular IBS/CBS, confirmado pelo contador.')
    if sale['payment'] not in ('Dinheiro','Pix'): raise FiscalError('Exportação inicial aceita somente dinheiro e Pix.')
    destinatario=None
    if ambiente==2:
        if sale.get('cliente') or sale.get('consumidor_cpf') or sale.get('consumidor_nome'): raise FiscalError('Use consumidor não identificado no teste, sem dados pessoais reais.')
    else:
        if sale.get('cliente'): raise FiscalError('Exportação de produção inicial: utilize consumidor de balcão, sem selecionar cliente cadastrado. Operações de pessoa jurídica exigem análise separada.')
        cpf=digits(sale.get('consumidor_cpf'))
        nome=str(sale.get('consumidor_nome') or '').strip()
        if nome and not cpf: raise FiscalError('Para identificar o consumidor nesta exportação, informe também um CPF válido.')
        if cpf:
            if not cpf_valid(cpf): raise FiscalError('CPF do consumidor inválido.')
            destinatario=dict(cpf=cpf,indIEDest=9)
            if nome: destinatario['xNome']=nome
    items=[]
    for idx,i in enumerate(sale['items']):
        if str(i.get('fiscal_confirmado','')).lower()!='sim': raise FiscalError('Revise e confirme tributação de '+i['name'])
        if len(digits(i.get('ncm')))!=8 or str(i.get('cfop')) not in ('5101','5102') or str(i.get('csosn'))!='102' or str(i.get('origem')) not in tuple('012345678') or str(i.get('pis')) not in ('07','08','09','99') or str(i.get('cofins')) not in ('07','08','09','99'): raise FiscalError('Tributação fora do cenário inicial: '+i['name'])
        gtin=i.get('gtin') or 'SEM GTIN'
        if gtin!='SEM GTIN' and not gtin_valid(str(gtin)): raise FiscalError('GTIN inválido ou interno: '+i['name']+'. Confira o GTIN oficial; mantenha o código interno separado.')
        unit=i.get('unidade')
        if unit not in ('UN','KG'):raise FiscalError('Unidade inválida')
        row=dict(cProd=str(i.get('codigo') or i['productId']),cean=gtin,xProd='NOTA FISCAL EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL' if ambiente==2 and idx==0 else i['name'],ncm=digits(i['ncm']),cfop=i['cfop'],uCom=unit,qCom=float(i['qty']),vUnCom=float(i['price']),vProd=float(i['subtotal']),ceanTrib=gtin,uTrib=unit,qTrib=float(i['qty']),vUnTrib=float(i['price']),indTot='1',imposto=dict(icms=dict(orig=i['origem'],cst='102'),pis=dict(cst=i['pis']),cofins=dict(cst=i['cofins'])))
        # CST 99: somente cenário sem destaque de contribuições, confirmado pelo contador.
        for tax, rate, value in [('pis','pPis','vPis'),('cofins','pCofins','vCofins')]:
            if str(i[tax])=='99':
                row['imposto'][tax].update(vbc=0, **{rate:0,value:0})
        if i.get('cest'):row['cest']=digits(i['cest'])
        items.append(row)
    total=float(sale['total']); received=float(sale.get('recebido',total)); troco=float(sale.get('troco',0))
    payload=dict(empresaId=empresa,tipoAmbiente=ambiente,ide=dict(serie=serie,numero=numero,modelo=65,natOp='VENDA DE MERCADORIA',tpNF=1,finNFe=1,indFinal=1,indPres=1,idDest=1,tpImp=4),emitente=dict(cnpj=digits(config['doc']),xNome=config['nome'],xFant='PADARIA SANTO ANTONIO',ie=digits(config['ie']),crt=1,endereco=dict(xLgr=config['logradouro'],nro=config['numero'],xBairro=config['bairro'],xMun=config['cidade'],cMun=digits(config['codigo_municipio']),uf='PR',cep=digits(config['cep']),cPais='1058',xPais='BRASIL')),itens=items,totais=dict(vProd=total,vnf=total,vbc=0,vicms=0,vbcst=0,vst=0,vFrete=0,vSeg=0,vDesc=0,vii=0,vipi=0,vpis=0,vcofins=0,vOutro=0),transporte=dict(modFrete=9),pagamento=dict(detalhes=[dict(indPag='0',tPag='01' if sale['payment']=='Dinheiro' else '17',vPag=received)],vTroco=troco))

    if destinatario is not None: payload['destinatario']=destinatario
    return payload
