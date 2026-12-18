"""PR, ambiente 2 exclusivamente. Um documento por lote síncrono."""
from copy import deepcopy
import os, ssl, http.client, tempfile, secrets, re, hashlib, base64
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from lxml import etree as E
import nfelib
from cryptography.hazmat.primitives import serialization as ser, hashes
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID
from wlg import FiscalError as Error, cnpj_valid

NS='http://www.portalfiscal.inf.br/nfe'
D='http://www.w3.org/2000/09/xmldsig#'
CAN='http://www.w3.org/TR/2001/REC-xml-c14n-20010315'
N='{'+NS+'}'
def root(tag,**attrs):return E.Element(N+tag,nsmap={None:NS},**attrs)
def add(parent,tag,value=None,**attrs):
    x=E.SubElement(parent,N+tag,**attrs)
    if value is not None:x.text=str(value).strip()
    return x
def fields(parent,**kw):
    for k,v in kw.items():add(parent,k,v)
def b64(v):return base64.b64encode(v).decode()
def sha(v):return b64(hashlib.sha1(v).digest())
def required(k):
    if not os.getenv(k):raise Error('Configure '+k+' no servidor.')
    return os.environ[k]
# Fontes de confiança exclusivas para o cliente HTTPS da SEFAZ.
import certifi, zipfile, io, urllib.request, functools
from cryptography import x509
ITI='https://acraiz.icpbrasil.gov.br/credenciadas/CertificadosAC-ICP-Brasil/'

def server_context():
    ctx=ssl.create_default_context()
    ctx.load_verify_locations(cafile=certifi.where())
    if os.getenv('SEFAZ_CA_FILE'):
        try:ctx.load_verify_locations(cafile=os.environ['SEFAZ_CA_FILE'])
        except OSError:raise Error('Confira o arquivo de autoridades em SEFAZ_CA_FILE.') from None
    # Intermediárias servem para construir a cadeia, sem dispensar a raiz.
    ctx.verify_flags &= ~getattr(ssl,'VERIFY_X509_PARTIAL_CHAIN',0)
    return ctx

def iti_read(name,limit):
    url=ITI+name
    with urllib.request.urlopen(url,timeout=5,context=ssl.create_default_context(cafile=certifi.where())) as r:
        if r.geturl()!=url:raise ValueError('endereço inesperado')
        raw=r.read(limit+1)
        if len(raw)>limit:raise ValueError('limite')
        return raw

@functools.lru_cache(maxsize=1)
def iti_chain(day):
    expected=iti_read('hashsha512.txt',8192).lower()
    raw=iti_read('ACcompactado.zip',8000000)
    if hashlib.sha512(raw).hexdigest().encode() not in re.findall(rb'[0-9a-f]{128}',expected):
        raise ValueError('SHA-512 divergente')
    pem=[];now=datetime.now(timezone.utc)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(i.file_size for i in z.infolist())>32000000:raise ValueError('limite')
        for i in z.infolist():
            if i.is_dir() or i.file_size>65536:continue
            data=z.read(i)
            try:
                ca=(x509.load_pem_x509_certificate(data) if b'-----BEGIN CERTIFICATE' in data else x509.load_der_x509_certificate(data))
                if not ca.extensions.get_extension_for_class(x509.BasicConstraints).value.ca:continue
                if not ca.not_valid_before_utc<=now<=ca.not_valid_after_utc:continue
                if 'ICP-Brasil' not in ca.subject.rfc4514_string():continue
                pem.append(ca.public_bytes(ser.Encoding.PEM))
            except (x509.ExtensionNotFound,ValueError):continue
    if not pem:raise ValueError('sem AC válida')
    return b''.join(pem).decode('ascii')

def connect_pr(ctx,host):
    for attempt in range(2):
        conn=http.client.HTTPSConnection(host,context=ctx,timeout=12)
        try:
            conn.connect()
            return conn
        except ssl.SSLCertVerificationError as exc:
            conn.close()
            msg=f'TLS SEFAZ-PR ({host}), código {exc.verify_code}: {exc.verify_message}.'
            if attempt or exc.verify_code not in (2,19,20,21):
                raise Error(msg+' Nenhum documento enviado nesta conexão.') from None
            try:
                ctx.load_verify_locations(cadata=iti_chain(datetime.now(timezone.utc).date()))
            except Exception as problem:
                raise Error(msg+' Cadeia do ITI indisponível ou inválida ('+type(problem).__name__+').') from None
        except Exception:
            conn.close()
            raise

def identity(cnpj):
    if not cnpj_valid(cnpj):raise Error('Confira o CNPJ do emitente.')
    p=os.getenv('SEFAZ_PFX_PATH')
    encoded=None if p else required('SEFAZ_PFX_BASE64')
    password=required('SEFAZ_PFX_PASSWORD')
    try:
        k,c,chain=pkcs12.load_key_and_certificates((Path(p).read_bytes() if p else base64.b64decode(encoded.strip(),validate=True)),password.encode())
        if not isinstance(k,rsa.RSAPrivateKey) or not c:raise ValueError()
        if not c.not_valid_before_utc<=datetime.now(timezone.utc)<=c.not_valid_after_utc:raise Error('A1 fora da validade.')
        if not any(re.search(r'(?<!\d)'+cnpj+r'(?!\d)',a.value) for a in c.subject.get_attributes_for_oid(NameOID.COMMON_NAME)):raise Error('CNPJ não confirmado no nome do titular do A1.')
        ctx=server_context()
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'cliente.pem'
            f.write_bytes(k.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption())+b''.join(i.public_bytes(ser.Encoding.PEM) for i in [c,*(chain or [])]))
            ctx.load_cert_chain(str(f))
        return k,c,ctx
    except (ValueError,OSError):raise Error('Confira arquivo A1, senha e cadeia de confiança.') from None

def sign(doc,info,key,cert):
    def ds(p,t,**kw):return E.SubElement(p,'{'+D+'}'+t,**kw)
    sig=E.Element('{'+D+'}Signature',nsmap={None:D})
    s=ds(sig,'SignedInfo')
    ds(s,'CanonicalizationMethod',Algorithm=CAN)
    ds(s,'SignatureMethod',Algorithm=D+'rsa-sha1')
    ref=ds(s,'Reference',URI='#'+info.get('Id'))
    tr=ds(ref,'Transforms')
    for alg in [D+'enveloped-signature',CAN]:ds(tr,'Transform',Algorithm=alg)
    ds(ref,'DigestMethod',Algorithm=D+'sha1')
    ds(ref,'DigestValue').text=sha(E.tostring(info,method='c14n'))
    ds(sig,'SignatureValue').text=b64(key.sign(E.tostring(s,method='c14n'),padding.PKCS1v15(),hashes.SHA1()))
    ds(ds(ds(sig,'KeyInfo'),'X509Data'),'X509Certificate').text=b64(cert.public_bytes(ser.Encoding.DER))
    doc.append(sig)

def create(p,key,cert):
    i=p['ide'];m=i['modelo'];em=p['emitente']
    now=datetime.now(ZoneInfo('America/Sao_Paulo'))
    cn=str(secrets.randbelow(89999999)+10000000)
    base=f"41{now:%y%m}{em['cnpj']}{m}{i['serie']:03}{i['numero']:09}1{cn}"
    dv=11-sum(int(v)*(2+j%8) for j,v in enumerate(base[::-1]))%11
    ch=base+str(dv if dv<10 else 0)
    doc=root('NFe');inf=add(doc,'infNFe',Id='NFe'+ch,versao='4.00')
    fields(add(inf,'ide'),cUF=41,cNF=cn,natOp=i['natOp'],mod=m,serie=i['serie'],nNF=i['numero'],dhEmi=now.isoformat(timespec='seconds'),tpNF=1,idDest=1,cMunFG=em['endereco']['cMun'],tpImp=i['tpImp'],tpEmis=1,cDV=ch[-1],tpAmb=2,finNFe=1,indFinal=1,indPres=1,procEmi=0,verProc='Padaria9.3')
    for tag,who in [('emit',em),('dest',p.get('destinatario'))]:
        if not who:continue
        z=add(inf,tag)
        for name in ('cnpj','cpf','xNome','xFant'):
            if name in who:add(z,name.upper() if name in ('cnpj','cpf') else name,who[name])
        ad=add(z,'enderEmit' if tag=='emit' else 'enderDest')
        for name in 'xLgr nro xCpl xBairro cMun xMun uf cep cPais xPais'.split():
            if name in who['endereco']:add(ad,name.upper() if name in ('uf','cep') else name,who['endereco'][name])
        if tag=='dest':add(z,'indIEDest',who['indIEDest'])
        if who.get('ie'):add(z,'IE',who['ie'])
        if tag=='emit':add(z,'CRT',1)
    for j,it in enumerate(p['itens'],1):
        det=add(inf,'det',nItem=str(j));pr=add(det,'prod')
        fields(pr,cProd=it['cProd'],cEAN=it['cean'],xProd=it['xProd'],NCM=it['ncm'])
        if it.get('cest'):add(pr,'CEST',it['cest'])
        fields(pr,CFOP=it['cfop'],uCom=it['uCom'],qCom=f"{it['qCom']:.4f}",vUnCom=f"{it['vUnCom']:.2f}",vProd=f"{it['vProd']:.2f}",cEANTrib=it['ceanTrib'],uTrib=it['uTrib'],qTrib=f"{it['qTrib']:.4f}",vUnTrib=f"{it['vUnTrib']:.2f}",indTot=1)
        tax=add(det,'imposto');ic=it['imposto']['icms']
        fields(add(add(tax,'ICMS'),'ICMSSN'+ic['cst']),orig=ic['orig'],CSOSN=ic['cst'])
        for name in ('PIS','COFINS'):
            cs=it['imposto'][name.lower()]['cst']
            group=add(add(tax,name),name+('Outr' if cs=='99' else 'NT'))
            add(group,'CST',cs)
            if cs=='99':fields(group,vBC='0.00',**{'p'+name:'0.00','v'+name:'0.00'})
    t=add(add(inf,'total'),'ICMSTot')
    for name in 'vBC vICMS vICMSDeson vFCP vBCST vST vFCPST vFCPSTRet vProd vFrete vSeg vDesc vII vIPI vIPIDevol vPIS vCOFINS vOutro vNF'.split():
        add(t,name,f"{p['totais']['vnf']:.2f}" if name in ('vProd','vNF') else '0.00')
    fields(add(inf,'transp'),modFrete=9)
    pay=p['pagamento'];pd=pay['detalhes'][0];pg=add(inf,'pag');dp=add(pg,'detPag')
    fields(dp,indPag=0,tPag=pd['tPag'],vPag=f"{pd['vPag']:.2f}")
    if pd['tPag']=='17':fields(add(dp,'card'),tpIntegra=2)
    if pay['vTroco']:add(pg,'vTroco',f"{pay['vTroco']:.2f}")
    rt=add(inf,'infRespTec')
    fields(rt,CNPJ=required('RT_CNPJ'),xContato=required('RT_NOME'),email=required('RT_EMAIL'),fone=required('RT_FONE'))
    if m==55:
        fields(rt,idCSRT=required('RT_ID_CSRT').zfill(2),hashCSRT=sha((required('RT_CSRT')+ch).encode()))
    else:
        fields(add(doc,'infNFeSupl'),qrCode='http://www.fazenda.pr.gov.br/nfce/qrcode?p='+ch+'|3|2',urlChave='http://www.fazenda.pr.gov.br/nfce/consulta')
    sign(doc,inf,key,cert)
    schema=E.XMLSchema(E.parse(str(Path(nfelib.__file__).parent/'nfe/schemas/v4_0/nfe_v4.00.xsd')))
    if not schema.validate(doc):raise Error('XML inválido: '+schema.error_log.last_error.message[:260])
    return ch,E.tostring(doc,encoding='unicode')

def call(ctx,m,op,f=None):
    path={55:'nfe',65:'nfce'}[m]
    service,method,tag,ret={
        'status':('NFeStatusServico4','nfeStatusServicoNF','consStatServ','retConsStatServ'),
        'emitir':('NFeAutorizacao4','nfeAutorizacaoLote','enviNFe','retEnviNFe'),
        'consultar':('NFeConsultaProtocolo4','nfeConsultaNF','consSitNFe','retConsSitNFe')
    }[op]
    msg=root(tag,versao='4.00')
    if op=='status':fields(msg,tpAmb=2,cUF=41,xServ='STATUS')
    elif op=='consultar':fields(msg,tpAmb=2,xServ='CONSULTAR',chNFe=f['chave'])
    else:
        xml=E.fromstring(f['xml'].encode())
        if xml.findtext('.//'+N+'tpAmb')!='2' or xml[0].get('Id')!='NFe'+f['chave']:raise Error('XML incompatível.')
        fields(msg,idLote=f['numero'],indSinc=1);msg.append(xml)
    ns=NS+'/wsdl/'+service
    envelope=f'<Envelope xmlns="http://www.w3.org/2003/05/soap-envelope"><Body><nfeDadosMsg xmlns="{ns}">'+E.tostring(msg,encoding='unicode')+'</nfeDadosMsg></Body></Envelope>'
    conn=connect_pr(ctx,'homologacao.'+path+'.sefa.pr.gov.br')
    try:
        conn.request('POST','/'+path+'/'+service,envelope.encode(),{'Content-Type':f'application/soap+xml; charset=utf-8; action="{ns}/{method}"'})
        resp=conn.getresponse()
        if resp.status!=200:raise Error('HTTP '+str(resp.status)+' na SEFAZ-PR.')
        result=E.fromstring(resp.read(2000000),parser=E.XMLParser(resolve_entities=False,no_network=True)).find('.//'+N+ret)
    finally:conn.close()
    if result is None or result.findtext(N+'tpAmb')!='2':raise Error('Resposta sem confirmação de homologação.')
    return interpret(result,f)

def interpret(r,f):
    code=r.findtext(N+'cStat')
    if f is None:return dict(status=code,mensagem=f"{code} • {r.findtext(N+'xMotivo')}")
    info=r.find(N+'protNFe/'+N+'infProt')
    if info is None or code not in ('104','100','150'):
        return dict(status='Sem autorização confirmada',mensagem=f"{code} • {r.findtext(N+'xMotivo')}")
    code=info.findtext(N+'cStat')
    msg=f"{code} • {info.findtext(N+'xMotivo')}"
    if info.findtext(N+'tpAmb')!='2' or info.findtext(N+'chNFe')!=f['chave']:raise Error('Protocolo de outra chave ou ambiente.')
    if code not in ('100','150'):return dict(status='Não autorizada',mensagem=msg)
    doc=E.fromstring(f['xml'].encode())
    protocol=info.findtext(N+'nProt','')
    if not re.fullmatch('[0-9]{15}',protocol) or info.findtext(N+'digVal')!=doc.findtext('.//{'+D+'}DigestValue'):raise Error('Protocolo ou resumo do XML divergente.')
    proc=root('nfeProc',versao='4.00');proc.append(doc);proc.append(deepcopy(info.getparent()))
    return dict(status='Autorizada em homologação',mensagem=msg,protocolo=protocol,processado=E.tostring(proc,encoding='unicode'))
