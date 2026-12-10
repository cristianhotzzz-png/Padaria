# Padaria Santo Antonio — V8.5 | Exportação fiscal manual

## Atualização
1. No site atual, aba Backup > Baixar backup JSON. Guarde em local protegido; contém dados de clientes e vendas. Não envie ao GitHub.
2. Extraia este ZIP e substitua os arquivos do repositório. Mantenha as variáveis de ambiente atuais: ADMIN_PASSWORD, OPERATOR_PASSWORD (opcional), CADASTROS_SEED_KEY (mesma chave existente), WLG_CLIENT_ID, WLG_CLIENT_SECRET, WLG_EMPRESA_ID e WLG_AMBIENTE=2. Não coloque chaves no GitHub.
3. Render: Build `pip install -r requirements.txt`; Start `gunicorn --workers 1 --threads 4 --timeout 60 app:app`.
4. Faça deploy. Se o banco foi reiniciado, restaure o backup completo antes de editar produtos ou registrar vendas. O SQLite gratuito é temporário; cadastros iniciais criptografados são recuperáveis, mas alterações e vendas novas não são. Mantenha backups fora do Render.

## Exportação
- Histórico de vendas e Solicitações de NF-e: Baixar XML interno. É um registro para conferência/digitação, não XML NF-e/NFC-e e não deve ser importado como uma nota fiscal. Não há assinatura, protocolo ou chave fictícia.
- Histórico de vendas > Exportar para WLG (JSON): exporta a estrutura documentada para POST /api/v1/nfe em https://fiscal.wlgsistemas.com.br/swagger, sem transmitir nada. Requer configuração e tributação conferidas, consumidor não identificado (teste), pagamento Pix/dinheiro, CRT 1 sem opção pelo regime regular IBS/CBS e cenário ICMS 102 / CFOP 5101 ou 5102 / PIS e COFINS 07, 08, 09 ou 99 conforme validação. As demais operações ficam bloqueadas. A série deve estar disponível no ambiente de homologação, no intervalo implementado 1–889. A série 900 não deve ser usada. O número é reservado localmente e reexportar a mesma venda recupera o mesmo JSON. Antes de exportar ou enviar, confirme a disponibilidade no WLG; o Render gratuito pode perder a reserva. Nunca retransmita sem conferir a operação anterior.
- No Swagger, autentique, cole o conteúdo do JSON no POST /api/v1/nfe e execute somente em homologação. Guarde o operationId retornado e consulte GET /api/v1/operacoes/{operationId}. Após cStat 100, baixe XML e DANFE por GET /api/v1/nfe/{chave}/xml e /danfe. O fluxo manual feito no Swagger não sincroniza automaticamente ao histórico do site. As operações anteriores iniciadas pelo nosso sistema continuam consultáveis.
- Não há transmissão automática nesta versão. A rota antiga de emissão foi desativada. Nenhuma emissão em produção. A documentação pública da WLG não confirma upload de XML não autorizado para emissão: Importar XML é descrito para notas de compra/recebidas; a API documentada recebe JSON. Não use o XML interno nessa opção. Emissão fiscal real exige credenciamento, CSC, tributação e guarda dos documentos; não use hospedagem temporária como única fonte de dados.

## Cadastro da empresa
Dados preenchidos automaticamente quando ausentes: razão social MARILZA PIEKARZ KUHN, CNPJ 24440319000104, IE 9071789940, Avenida Coronel Rogerio Borba, 1297, Centro, Reserva/PR, CEP 84320000, código IBGE 4121703. Fontes: consulta ReceitaPR de 10/12/2026 enviada pelo usuário (ativo, Simples Nacional desde 06/2021, CNAE principal 1091-1/02) e IBGE. Não substitui campos já preenchidos, exceto a razão social genérica padrão. A tela WLG deve ser atualizada separadamente. Não foram inferidos CRT, opção IBS/CBS, CSC, credenciamento, série, número ou confirmação do contador.

## Revisão dos produtos
311 produtos, 41 clientes e 4 fornecedores mantidos com os preços e unidades originais. Os cadastros iniciais permanecem criptografados com a mesma chave. REVISAO_PRODUTOS.csv contém triagem individual, códigos antigos, 125 candidatos de NCM (não necessariamente diferentes do cadastro), fontes e pendências. A consulta está disponível na tela Produtos e na edição de cada produto. 13 GTINs de aparência interna ou inválidos foram removidos do campo fiscal no seed novo; o código de barras comercial foi preservado. Em backups anteriores o valor antigo poderá voltar e a validação do exportador bloqueará seu uso até revisão. Dígito de controle não comprova atribuição oficial do GTIN.
Nenhum NCM candidato foi declarado classificação definitiva; não foi atribuído CFOP, CSOSN, CEST, PIS/COFINS ou origem por suposição. A descrição comercial não basta para determinar esses códigos: verificar composição, embalagem, fabricação própria/revenda, XML de entrada, ST, regime e condições da operação. Nem a Receita nem o IBGE disponibilizam a tributação definitiva de cada SKU pelo nome comercial. A tabela integral Classif não pôde ser baixada neste ambiente. Os dados fiscais antigos, inclusive CEST e origem, permanecem pendentes; a marcação de revisão pelo contador não foi aplicada automaticamente. Preços não foram alterados.

## Fontes
- Receita Federal, NCM e Classif: https://www.gov.br/receitafederal/pt-br/assuntos/aduana-e-comercio-exterior/classificacao-fiscal-de-mercadorias/download-ncm-nomenclatura-comum-do-mercosul
- IBGE Reserva: https://www.ibge.gov.br/cidades-e-estados/pr/reserva.html
- WLG, emissão pela API: https://wlgsistemas.com.br/blog/como-emitir-nfe-pela-api
- WLG, importação XML de compra: https://wlgsistemas.com.br/blog/como-importar-xml-da-nota-de-compra
- Receita Federal, CFOP: https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/acoes-e-programas/facilitacao/anexo-ecf-cfop
- Referências por grupo: ver REVISAO_PRODUTOS.csv. Referências de classificação são exemplos condicionais, não parecer tributário individual.

## Testes
Sintaxe Python e JavaScript, testes unitários de importação, payload WLG, XML interno, defaults da empresa, numeração e GTIN. Sem envio de nota e sem acesso às contas WLG/Render do usuário. Testes completos Flask e integração externa não realizados neste ambiente (Flask indisponível). Não houve deploy.
