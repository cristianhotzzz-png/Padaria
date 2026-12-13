const portalLink='<a href="https://app.wlgsistemas.com.br/" target="_blank" rel="noopener noreferrer">Abrir emissor WLG ↗</a>';
function fiscalCenter(){
 const sales=data.vendas.filter(x=>x.solicitar_nfce||x.wlg||x.portal_pendente||x.exportacao_wlg||x.emissao_manual);
 return head('Central fiscal','NF-e para destinatário cadastrado e NFC-e para o consumidor no balcão.')+
 `<section class="panel"><div class="row"><button onclick="go('pdv')">Nova NFC-e • 65</button>
 <button onclick="go('notas')">Nova NF-e • 55</button>
 <button class="secondary" onclick="testWlg()">Testar conexão</button>
 <button class="secondary" onclick="refreshFiscal()">Atualizar</button></div>
 <p><b>Envio direto · ${wlgAmbiente==='1'?'Produção':wlgAmbiente==='2'?'Homologação — sem valor fiscal':'Ambiente inválido'}</b> · Dinheiro ou Pix. Para venda já registrada, use o histórico. Não refaça a venda.</p>
 ${database==='sqlite-render-temporary'?'<div class="warning">Banco temporário. Guarde XML, numeração e backup fora do servidor antes de qualquer atualização.</div>':''}
 </section><h2>NFC-e • Cupom fiscal</h2>`+(sales.length?history(sales,false):'<p>Nenhuma NFC-e solicitada.</p>')+
 '<h2>NF-e • Modelo 55</h2>'+history(data.notas,true);
}
async function refreshFiscal(){try{await load();render()}catch(e){alert(e.message)}}
function fiscalSummary(x,fiscal){
 const c=x.cliente||{};
 return [`${fiscal?'NF-e 55':'NFC-e 65'} • Registro interno #${x.id} • ${new Date(x.date).toLocaleString('pt-BR')}`,
 c.nome||x.consumidor_nome||'Consumidor',c.doc||x.consumidor_cpf,c.ie&&'IE '+c.ie,
 [c.logradouro||c.endereco,c.numero,c.complemento,c.bairro,c.cidade,c.uf,c.cep,c.codigo_municipio].filter(Boolean).join(', '),
 ...x.items.map(i=>`${i.codigo||''} ${i.name} — ${i.qty} ${i.unidade||''} × ${money(i.price)} = ${money(i.subtotal)}`),
 `Total ${money(x.total)} • ${x.payment}`,x.recebido&&`Recebido ${money(x.recebido)} • Troco ${money(x.troco)}`,x.observacao].filter(Boolean).join('\n')
}
function fiscalReview(id,fiscal){
 const x=data[fiscal?'notas':'vendas'].find(r=>r.id===id);
 if(!x||role!=='admin')return;
 const summary=fiscalSummary(x,fiscal);
 $('main').innerHTML=head(fiscal?'Solicitação de NF-e':'Solicitação de NFC-e', 'Confira os dados antes de escolher o canal de emissão.')+
 `<section class="panel"><pre style="white-space:pre-wrap;overflow-wrap:anywhere;font:inherit;line-height:1.7">${esc(summary)}</pre>
 ${wlgButtons(x,fiscal,true)} <button class="secondary" onclick="go('central')">Central fiscal</button></section>`;
 const copy=$('copyFiscal');
 if(copy)copy.onclick=async()=>{try{await navigator.clipboard.writeText(summary);copy.textContent='Dados copiados'}catch{alert('Selecione e copie o resumo acima.')}};
}
async function reservePortal(id,fiscal){
 if(busy||!confirm('Continuar pelo portal WLG? O envio direto deste registro ficará bloqueado para evitar duplicidade. Confira se a nota já existe antes de emitir.'))return;
 busy=true;
 try{
  await api('/api/'+(fiscal?'notas':'vendas')+'/'+id+'/situacao','POST',{action:'portal'});
  await load();fiscalReview(id,fiscal);
 }catch(e){alert(e.message);await refreshFiscal()}finally{busy=false}
}
