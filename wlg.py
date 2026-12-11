"""WLG Fiscal API: explicit direct transmission or manual export in either environment."""
import os,json,urllib.request,urllib.error,re,time,threading
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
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
import fiscal_checks

def gtin_valid(s):
    return (len(s) in (8,12,13,14) and s.isascii() and s.isdigit() and len(set(s))>1 and not s.startswith(('700000','000000','224440')) and (sum(int(c)*(3 if j%2==0 else 1) for j,c in enumerate(reversed(s[:-1])))+int(s[-1]))%10==0)
def cnpj_valid(s):
    s=digits(s)
    if len(s)!=14 or len(set(s))==1:return False
    for n,weights in ((12,(5,4,3,2,9,8,7,6,5,4,3,2)),(13,(6,5,4,3,2,9,8,7,6,5,4,3,2))):
        r=sum(int(a)*b for a,b in zip(s[:n],weights))%11
        if int(s[n])!=(0 if r<2 else 11-r):return False
    return True

def recipient55(sale,ambiente):
    cl=sale.get('cliente') or {}
    if str(cl.get('consumidor_final',''))!='1':raise FiscalError('NF-e inicial: somente consumidor final. Confirme o destino real e cadastre consumidor final = 1 se aplicável. Revenda/industrialização exige outro perfil.')
    if ambiente==2 and str(cl.get('cliente_teste','')).lower()!='sim':raise FiscalError('Em homologação, use cadastro fictício destinado a testes, sem dados pessoais reais.')
    if ambiente==1 and str(cl.get('cliente_teste','')).lower()=='sim':raise FiscalError('Cadastro de teste não pode ser usado em produção.')
    doc=digits(cl.get('doc')); name=str(cl.get('nome','')).strip()
    if not name or not (cpf_valid(doc) or cnpj_valid(doc)):raise FiscalError('Confira nome e CPF/CNPJ do destinatário.')
    if str(cl.get('uf','')).upper()!='PR':raise FiscalError('NF-e inicial limitada a vendas internas do Paraná.')
    required=('logradouro','numero','bairro','cidade','codigo_municipio','cep')
    if any(not str(cl.get(k,'')).strip() for k in required) or len(digits(cl.get('cep')))!=8 or not re.fullmatch(r'41[0-9]{5}',digits(cl.get('codigo_municipio'))):raise FiscalError('Complete endereço, CEP e código IBGE do cliente no cadastro; recrie a solicitação se ainda não exportada.')
    ind=str(cl.get('ind_ie','')).strip(); ie=digits(cl.get('ie'))
    if ind not in ('1','2','9') or (ind=='1' and (len(ie)!=10 or len(doc)!=14)) or (ind=='2' and len(doc)!=14):raise FiscalError('Confira indicador IE do destinatário (1 contribuinte, 2 isento quando permitido, 9 não contribuinte) e IE real.')
    dest=dict(xNome='NF-E EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL' if ambiente==2 else name,indIEDest=int(ind),endereco=dict(xLgr=cl['logradouro'],nro=cl['numero'],xBairro=cl['bairro'],xMun=cl['cidade'],cMun=digits(cl['codigo_municipio']),uf='PR',cep=digits(cl['cep']),cPais='1058',xPais='BRASIL'))
    dest['cpf' if len(doc)==11 else 'cnpj']=doc
    if ind=='1':dest['ie']=ie
    if cl.get('complemento'):dest['endereco']['xCpl']=cl['complemento']
    if cl.get('email'):dest['email']=cl['email']
    return dest

def build(sale,config,serie,numero,empresa,ambiente=2,modelo=65):
    if modelo not in (55,65):raise FiscalError('Modelo fiscal inválido.')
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
    if modelo==55:
        destinatario=recipient55(sale,ambiente)
    elif ambiente==2:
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
        pair=(str(i.get('cfop')),str(i.get('csosn')))
        if len(digits(i.get('ncm')))!=8 or pair not in (('5101','102'),('5102','102'),('5405','500')) or str(i.get('origem')) not in tuple('012345678') or str(i.get('pis')) not in ('04','06','07','08','09','99') or str(i.get('cofins')) not in ('04','06','07','08','09','99'): raise FiscalError('Tributação fora dos cenários suportados: '+i['name'])
        if pair==('5405','500') and len(digits(i.get('cest')))!=7:raise FiscalError('Informe CEST validado para revenda com ST: '+i['name'])
        if i.get('cest') and len(digits(i['cest']))!=7:raise FiscalError('CEST inválido: '+i['name'])
        issue=fiscal_checks.cest_issue(digits(i['ncm']),digits(i.get('cest')))
        if issue:raise FiscalError(i['name']+': '+issue)
        gtin=i.get('gtin') or 'SEM GTIN'
        if gtin!='SEM GTIN' and not gtin_valid(str(gtin)): raise FiscalError('GTIN inválido ou interno: '+i['name']+'. Confira o GTIN oficial; mantenha o código interno separado.')
        unit=i.get('unidade')
        if unit not in ('UN','KG'):raise FiscalError('Unidade inválida')
        row=dict(cProd=str(i.get('codigo') or i['productId']),cean=gtin,xProd='NOTA FISCAL EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL' if ambiente==2 and idx==0 else i['name'],ncm=digits(i['ncm']),cfop=i['cfop'],uCom=unit,qCom=float(i['qty']),vUnCom=float(i['price']),vProd=float(i['subtotal']),ceanTrib=gtin,uTrib=unit,qTrib=float(i['qty']),vUnTrib=float(i['price']),indTot='1',imposto=dict(icms=dict(orig=i['origem'],cst=str(i['csosn'])),pis=dict(cst=i['pis']),cofins=dict(cst=i['cofins'])))
        # CST 99: somente cenário sem destaque de contribuições, confirmado pelo contador.
        for tax, rate, value in [('pis','pPis','vPis'),('cofins','pCofins','vCofins')]:
            if str(i[tax])=='99':
                row['imposto'][tax].update(vbc=0, **{rate:0,value:0})
        if i.get('cest'):row['cest']=digits(i['cest'])
        items.append(row)
    try:
        total_d=Decimal(str(sale['total'])); received_d=Decimal(str(sale.get('recebido',total_d))); troco_d=Decimal(str(sale.get('troco',0)))
        if not all(v.is_finite() and v>=0 for v in (total_d,received_d,troco_d)) or total_d<=0 or received_d-troco_d!=total_d or total_d!=sum(Decimal(str(i['subtotal'])) for i in sale['items']):raise ValueError()
        if not items or any(Decimal(str(i['qty']))<=0 or Decimal(str(i['price']))<0 or (Decimal(str(i['qty']))*Decimal(str(i['price']))).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)!=Decimal(str(i['subtotal'])) for i in sale['items']):raise ValueError()
    except (ValueError,InvalidOperation):raise FiscalError('Confira quantidades, preços, totais e pagamento da operação.')
    total=float(total_d); received=float(received_d); troco=float(troco_d)
    payload=dict(empresaId=empresa,tipoAmbiente=ambiente,ide=dict(serie=serie,numero=numero,modelo=modelo,natOp='VENDA DE MERCADORIA',tpNF=1,finNFe=1,indFinal=1,indPres=1,idDest=1,tpImp=4 if modelo==65 else 1),emitente=dict(cnpj=digits(config['doc']),xNome=config['nome'],xFant='PADARIA SANTO ANTONIO',ie=digits(config['ie']),crt=1,endereco=dict(xLgr=config['logradouro'],nro=config['numero'],xBairro=config['bairro'],xMun=config['cidade'],cMun=digits(config['codigo_municipio']),uf='PR',cep=digits(config['cep']),cPais='1058',xPais='BRASIL')),itens=items,totais=dict(vProd=total,vnf=total,vbc=0,vicms=0,vbcst=0,vst=0,vFrete=0,vSeg=0,vDesc=0,vii=0,vipi=0,vpis=0,vcofins=0,vOutro=0),transporte=dict(modFrete=9),pagamento=dict(detalhes=[dict(indPag='0',tPag='01' if sale['payment']=='Dinheiro' else '17',vPag=received)],vTroco=troco))

    if destinatario is not None: payload['destinatario']=destinatario
    return payload


def operation_fields(r,require_id=False):
    import uuid
    if not isinstance(r,dict):raise FiscalError('Resposta de operação inválida.')
    out={k:r[k] for k in ('status','cStat','protocolo','mensagem','chave') if k in r and isinstance(r[k],(str,int))}
    for target,source in [('chave','chaveNfe'),('mensagem','motivoErro')]:
        if not out.get(target) and isinstance(r.get(source),str):out[target]=r[source]
    if require_id:
        try:out['operationId']=str(uuid.UUID(str(r.get('operationId',''))))
        except ValueError:raise FiscalError('WLG não retornou identificador de operação válido.') from None
    if not out:raise FiscalError('Resposta fiscal sem status reconhecido.')
    return out

def validate_xml(raw,chave,ambiente,protocolo):
    from xml.etree import ElementTree as ET
    ns={'n':'http://www.portalfiscal.inf.br/nfe'}
    try:
        root=ET.fromstring(raw)
        inf=root.find('.//n:infNFe',ns); prot=root.find('.//n:infProt',ns)
        if root.tag!='{http://www.portalfiscal.inf.br/nfe}nfeProc' or inf is None or prot is None:raise ValueError()
        if inf.get('Id')!='NFe'+chave or inf.findtext('n:ide/n:tpAmb',namespaces=ns)!=str(ambiente):raise ValueError()
        if any(prot.findtext('n:'+k,namespaces=ns)!=v for k,v in [('chNFe',chave),('tpAmb',str(ambiente)),('cStat','100'),('nProt',protocolo)]):raise ValueError()
    except (ET.ParseError,ValueError,TypeError):raise FiscalError('XML retornado não confere com chave, protocolo ou ambiente autorizado.') from None
