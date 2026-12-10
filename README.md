# Padaria Santo Antonio — V8.8 | NF-e e NFC-e para WLG

## V8.8 — exportação manual modelo 55
- Visual da V8.7 e cadastros criptografados preservados. Nenhuma nota é transmitida automaticamente.
- Em Configurações, informe série e próximo número de NF-e 55 separadamente da NFC-e 65, no ambiente correto. Confira a WLG; não utilize uma série/número ocupado. WLG_AMBIENTE determina o ambiente do exportador.
- Em Clientes, complete CPF/CNPJ, endereço, município e código IBGE, indicador de IE e consumidor final (1 apenas se verdadeiro). Homologação exige cliente fictício marcado como teste. Produção bloqueia esse cadastro de teste.
- Em Solicitações de NF-e, selecione o destinatário e os produtos efetivamente vendidos, com quantidades, unidades, preços e forma de pagamento reais; crie a solicitação e clique em Exportar NF-e 55 para WLG. Se corrigir dados dos produtos ou clientes depois de criar uma solicitação ainda não exportada, cancele o pedido interno e recrie-o com os dados certos; registros são snapshots. Nunca duplique uma nota já enviada.
- Escopo do modelo 55: venda interna PR, consumidor final, CRT 1, dinheiro/Pix, sem opção pelo regime regular IBS/CBS. Suporta pares 5101/102, 5102/102 e 5405/500 para ST anterior, CST PIS/COFINS 04/06/07/08/09/99 sem destaque quando efetivamente aplicáveis e confirmados. CEST obrigatório no cenário ST. Não calcula tributos retidos, FCP, créditos nem tributos aproximados; se exigidos na operação, complete com orientação do contador no emissor e não use o JSON sem a revisão necessária. Operações de revenda pelo destinatário, interestaduais, a prazo, cartão e demais casos não são suportados nesta versão. Nenhum código ou quantidade foi inventado/preenchido automaticamente.
- Abra o JSON no Swagger WLG, POST /api/v1/nfe, somente após validar todos os campos, autorização de uso, credenciamento, numeração e homologação. Salve operationId e XML/DANFE autorizados fora do Render. Depois registre a emissão autorizada na solicitação usando a mesma série/número e a chave oficial; o registro é manual, não verifica a SEFAZ. Não reenvie sem conferir WLG. Testes são registros separados e nunca convertidos para produção.
- Guardar a numeração permanentemente fora do Render gratuito é indispensável. Emissão de produção não foi testada; não é garantia de autorização fiscal. Testes locais: 20 unitários de regras/exportação/importação, sintaxe Python/JS; Flask não disponível no ambiente. Sem deploy, sem emissão real.

## Histórico da versão anterior

## V8.7 — atualização exclusivamente visual
- Novo layout responsivo inspirado na referência aprovada: marca ilustrativa, banner de padaria, menu com ícones, atalhos e painel de resumo com valores calculados dos registros existentes, sem números fictícios.
- Backend Python, banco, importação, regras fiscais, integração WLG, permissões e código de impressão térmica da V8.6 mantidos. A exportação fiscal continua manual.
- Inclua a pasta `static/` e `templates/index.html` no GitHub. Para aplicar exclusivamente a alteração visual sobre a V8.6, esses são os únicos arquivos operacionais alterados/adicionados.
- Testes V8.7: sintaxe Python/JS, 13 testes unitários sem Flask, teste Chromium com dados e API simulados (painel, navegação, carrinho, conclusão, histórico e cupom; desktop/mobile). Teste integrado Flask indisponível neste ambiente; nenhum deploy ou envio à WLG realizado.

As instruções abaixo referem-se ao fluxo anterior de NFC-e; o escopo da V8.8 está descrito acima.

## Atualização
1. No site atual, aba Backup > Baixar backup JSON. Guarde em local protegido; contém dados de clientes e vendas. Não envie ao GitHub.
2. Extraia este ZIP e substitua os arquivos do repositório. Mantenha as variáveis de ambiente atuais: ADMIN_PASSWORD, OPERATOR_PASSWORD (opcional), CADASTROS_SEED_KEY (mesma chave existente), WLG_CLIENT_ID, WLG_CLIENT_SECRET, WLG_EMPRESA_ID e WLG_AMBIENTE=2 (homologação) ou 1 (produção após validação). Não coloque chaves no GitHub.
3. Render: Build `pip install -r requirements.txt`; Start `gunicorn --workers 1 --threads 4 --timeout 60 app:app`.
4. Faça deploy. Se o banco foi reiniciado, restaure o backup completo antes de editar produtos ou registrar vendas. O SQLite gratuito é temporário; cadastros iniciais criptografados são recuperáveis, mas alterações e vendas novas não são. Mantenha backups fora do Render.

## Exportação manual e produção
- O ambiente padrão continua sendo homologação. No Render, WLG_AMBIENTE=1 permite exportar JSON para produção; WLG_AMBIENTE=2 mantém homologação. Não confundir a configuração no WLG com o valor no Render. A rota de transmissão direta continua desativada. Exportar não autoriza, emite, assina ou transmite uma nota.
- Em Configurações, informe a série e próximo número de PRODUÇÃO confirmados na WLG. Os campos de homologação são separados e nunca usados como padrão em produção. Não reutilize número autorizado ou reservado. O intervalo implementado é 1–889.
- Antes de usar produção, confirme credenciamento NFC-e PR, CSC de produção, autorização de uso do software, certificado válido, CRT e IBS/CBS, dados tributários, requisitos de informação de tributos e a autorização de um teste anterior. Não marque confirmação do contador sem conferência efetiva.
- Histórico > Exportar para WLG (JSON): em produção, exige confirmações explícitas de venda real, numeração disponível, prontidão fiscal e guarda externa. O JSON contém tipoAmbiente=1 e descrições reais; a identificação opcional por CPF válido e nome pode ser enviada. Em homologação usa tipoAmbiente=2 e mantém consumidor não identificado. Não altere o ambiente de JSON já reservado. Não exporte vendas fictícias em produção. A numeração exibida deve coincidir com a numeração validada pelo servidor. Reexportação só no mesmo ambiente, sem reservar outro número. Uma venda com tentativa anterior de emissão pelo site não pode ser exportada novamente.
- Escopo inicial: balcão interno, dinheiro/Pix, CRT 1 sem opção pelo regime regular IBS/CBS, CFOP 5101 ou 5102, CSOSN 102, PIS/COFINS 07/08/09/99 sem destaque, conforme contador. Cliente cadastrado não é suportado nesta exportação inicial; CPF manual é opcional em produção, e nome sem CPF não é enviado (bloqueado). Outras operações, formas de pagamento e obrigações específicas não estão implementadas. Consulte o contador sobre os valores aproximados dos tributos e demais campos exigidos; este pacote não constitui validação fiscal integral.
- No Swagger https://fiscal.wlgsistemas.com.br/swagger, autentique e cole o JSON em POST /api/v1/nfe apenas depois de confirmar o ambiente e a inexistência de emissão anterior. Guarde o operationId e consulte GET /api/v1/operacoes/{operationId}; depois de autorização, baixe XML e DANFE por GET /api/v1/nfe/{chave}/xml e /danfe. O histórico do site não sincroniza automaticamente com os envios manuais pelo Swagger. Os registros de testes anteriores permanecem consultáveis.
- Render gratuito NÃO garante guarda de vendas nem reserva de numeração. Mantenha controle permanente externo de cada venda/número/exportação e XML/protocolo autorizado, além de backups. Confira o portal antes de toda transmissão, inclusive após reiniciar/restaurar. Não opere fiscalmente se não tiver armazenamento seguro e controle de duplicidade fora do Render. Emissão automática e sincronização fiscal não foram implementadas.
- Baixar XML interno: registro para conferência, não XML NF-e/NFC-e autorizado e não deve ser importado como nota fiscal. A API WLG documenta emissão por JSON; XML fiscal só após autorização.
- Fontes adicionais: https://wlgsistemas.com.br/blog/como-emitir-nfe-pela-api ; https://sped.fazenda.pr.gov.br/NFCe/Pagina/Credenciamento-de-emissores ; https://sped.fazenda.pr.gov.br/NFCe/Pagina/Codigo-de-Seguranca-do-Contribuinte-CSC .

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
Sintaxe Python e JavaScript, testes unitários de importação, payload WLG, XML interno, defaults da empresa, numeração, GTIN e geração de JSON nos dois ambientes. Sem envio de nota e sem acesso às contas WLG/Render do usuário. Testes completos Flask e integração externa não realizados neste ambiente (Flask indisponível). Não houve deploy.
