// Executar somente na página da Padaria Santo Antonio V1, autenticado.
// Pause operações durante a exportação. Salva localmente, não envia a terceiros.
(async () => {
  const records = [];
  for (const kind of ['clientes','fornecedores','produtos','vendas','notas','config']) {
    const r = await fetch('/api/'+kind, {credentials:'same-origin',cache:'no-store'});
    if (!r.ok) throw new Error('Falha ao exportar '+kind+'; nenhum backup gerado');
    const rows = await r.json();
    if (!Array.isArray(rows)) throw new Error('Resposta inesperada: '+kind);
    for (const {id,...data} of rows) records.push({kind,id,data});
    console.log(kind, rows.length);
  }
  const blob = new Blob([JSON.stringify({format:'padaria-santo-antonio-backup',version:1,records},null,2)],{type:'application/json'});
  const url=URL.createObjectURL(blob), a=document.createElement('a');
  a.href=url; a.download='padaria-backup-v1.json'; a.click();
  setTimeout(()=>URL.revokeObjectURL(url),2000);
  console.log('Total de registros exportados:', records.length);
})();
