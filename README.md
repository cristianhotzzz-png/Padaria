# Padaria Santo Antonio — V7.1 SQLite (Render gratuito)

## Atualização segura
1. Se a V5 estiver funcionando, entre como administrador e baixe um backup JSON na aba Backup antes de qualquer deploy. Não apague o banco antigo.
2. Publique somente os arquivos deste ZIP de código no repositório. O JSON `Importacao_Cadastros_Padaria_V6.json`, entregue separadamente, contém dados pessoais e NÃO deve ser enviado ao GitHub, nem mesmo a um repositório privado como procedimento de implantação.
3. Render: Python, Build Command `pip install -r requirements.txt`, Start Command `gunicorn --workers 1 --threads 4 --timeout 60 app:app`.
4. Mantenha `ADMIN_PASSWORD` (mínimo 8 caracteres; use senha forte nova), `OPERATOR_PASSWORD` opcional e diferente. Não precisa DATABASE_URL, SECRET_KEY, certificado A1 ou token Focus.
5. Para uso comercial no Render, configure disco persistente montado em `/var/data` e `DB_PATH=/var/data/padaria.db`. Sem disco persistente o banco pode ser perdido em novos deploys ou reinicializações; o modo gratuito é somente para teste. Se estiver migrando de outro caminho de banco, restaure o backup V5 no novo banco vazio antes de importar os cadastros.
6. Acesse o site como administrador, aba Backup > Importar cadastros do sistema antigo. Selecione o JSON separado, clique Conferir arquivo e revise conflitos. Clique Importar cadastros. Baixe um novo backup após a operação.
7. Confira os produtos, valores, clientes e fornecedores; realize uma venda de teste e solicitação interna de NF-e. Teste novamente após reinicialização planejada apenas quando houver backup e disco persistente confirmado.

## Conversão dos dados
- 312 produtos de origem, 311 ativos importáveis, um inativo excluído. 41 clientes e 4 fornecedores, excluído o cadastro genérico CONSUMIDOR que figurava nos dois grupos.
- Preços da tabela ativa GERAL, filial 1. Um produto tem divergência de preço no cadastro principal: SONHO DE GOIABADA PQ (R$ 1,00 no cadastro, R$ 2,00 em GERAL); foi usado R$ 2,00 e mantido o preço original em metadados.
- Códigos internos e códigos de barras originais preservados. GTIN só preenchido se passou na verificação de comprimento e dígito de controle; não confirma a atribuição fiscal do GTIN.
- NCM divergente entre as duas fontes foi deixado em branco, com ambos os valores preservados. CFOP e CSOSN não foram inferidos. CST PIS/COFINS zero ou ausente não foi interpretado como código válido. CEST e origem são históricos, todos os produtos requerem conferência fiscal.
- Clientes com mesmo CNPJ e endereços distintos foram preservados como registros de origem distintos. Documentos vazios continuam vazios. Nenhum dado tributário foi inventado.
- Importação não sobrescreve registros existentes: semelhanças por código/barras/nome+unidade para produtos, documento ou nome quando documento falta para pessoas, são listadas para conferência. Reimportação da mesma origem/ID não cria duplicatas. IDs internos novos não reaproveitam IDs antigos.
- Sem importação de vendas, notas antigas, estoque ou credenciais: não estavam no ZIP exportado.
- NF-e oficial continua externa. A solicitação impressa não tem valor fiscal. Os dados fiscais devem ser validados com contador e os prazos de emissão respeitados.

## Verificação
`python test_import.py` testa importação, prévia, conflito, reimportação e atomicidade. `python test_manual.py` é o teste anterior de fluxo manual (requer Flask).
A sintaxe Python/JS e o importador SQLite foram verificados no ambiente de desenvolvimento. O servidor completo depende de Flask e ainda deve ser testado no Render/local.

## V7 — Elgin i9 / bobina 80 mm
- Faça backup JSON antes do deploy. Mesma estrutura SQLite; sem migração de tabela. Em Render gratuito os arquivos locais são temporários; use disco persistente para uso real.
- Configure a Elgin i9 no Windows e teste uma página nas propriedades da impressora. Configure papel de 80 mm no driver (área útil aproximada de 72 mm) e guilhotina, se disponível.
- No PDV, escolha o pagamento e, para dinheiro, informe opcionalmente o valor recebido. Clique em Finalizar venda e imprimir. A venda é registrada antes de abrir o diálogo de impressão. Se cancelar o diálogo, a venda continua registrada: reimprima no histórico, não registre outra venda.
- No Chrome selecione a Elgin i9, tamanho de papel conforme driver, escala 100%, margens nenhuma e desative cabeçalhos e rodapés. A impressão abre o diálogo padrão: sem impressão silenciosa ou comando ESC/POS direto.
- Solicitações de NF-e também têm cupom interno, sem valor fiscal. O layout A4 anterior permanece disponível.
- Teste de sintaxe Python e JavaScript realizado; teste físico da impressora e execução Flask ainda necessários.

## V7.1 — uso gratuito
- Não exige disco pago ou banco externo. Mantenha o caminho padrão `padaria.db` (deixe DB_PATH ausente se não utiliza disco). Se já existe banco em outro caminho, exporte antes de alterar.
- O aviso destacado foi movido para Backup; o painel inicial continua mostrando o status de armazenamento e ganhou um botão Baixar backup para o administrador.
- No Render gratuito, reinicializações e deploys podem apagar todos os registros posteriores ao último backup. Não há persistência garantida, nem recuperação automática. Faça backup ao encerrar cada turno e antes de atualizar, e guarde o arquivo fora do servidor em local seguro. Restaure o backup mais recente em banco vazio; a importação V6 contém apenas cadastros antigos, não as vendas novas. Não envie dados pessoais ao GitHub.
- Login, PDV, impressão Elgin i9, cadastros e solicitações de NF-e preservados.

## V8.0 — WLG, somente homologação
Antes do deploy, exporte o backup atual. SQLite no Render gratuito é temporário; não use esta versão para emissão fiscal real. Não existe migração de banco nem alteração dos registros anteriores. Mantenha ADMIN_PASSWORD e demais ajustes anteriores. No Render, configure WLG_CLIENT_ID, WLG_CLIENT_SECRET (regenere o segredo exposto), WLG_EMPRESA_ID=e6f76c49-03a8-4b14-9fcf-9229cf4c9385 e WLG_AMBIENTE=2. Nunca coloque chaves no GitHub. O ambiente 1 está bloqueado no código.

Configurações > complete IE, endereço, código IBGE, CRT e regime IBS/CBS com o contador; confirme fiscal apenas após revisão. O botão Testar conexão WLG verifica a empresa na API sem transmitir nota. Em Produtos, revise NCM, CFOP, CSOSN, origem, PIS/COFINS e GTIN; marque fiscal_confirmado=sim apenas para o produto validado. O cenário inicial é deliberadamente restrito a CRT 1 sem opção pelo regime regular, CSOSN 102, CFOP 5101/5102, PIS/COFINS 07/08/09, dinheiro/Pix, operação interna presencial, sem identificação do consumidor. Não adote esses códigos apenas para passar no teste. Confirme CSC, credenciamento e numeração de homologação com a WLG. Registre uma venda fictícia sem cliente e sem CPF/nome; Histórico > Emitir NFC-e teste (administrador), informe série e número ainda não usados na homologação, confira antes no portal. Consulte WLG e, se cStat 100, abra DANFE e XML. Em caso de erro/timeout, não reenvie: verifique o portal. O controle de duplicidade local não sobrevive à perda do SQLite. O DANFE de teste vem da WLG; formato físico depende do PDF e do driver, selecione Elgin i9 80 mm e confira. Nome/CPF opcionais são gravados nas vendas internas novas e exibidos na impressão interna/PDF; não são enviados neste teste. NF-e 55 manual permanece.

Referência: https://wlgsistemas.com.br/api-emissao-nfe e JSON de exemplo do Swagger fornecido pelo usuário. Não foi realizada emissão real nem verificação física; produção exige persistência segura, numeração, guarda XML, revisão fiscal e validação do fluxo com WLG. Testes locais de payload, CPF, importação e sintaxe. Flask indisponível neste ambiente, testes HTTP completos pendentes.

## V8.1 — cadastros iniciais criptografados
Antes do deploy, faça backup completo. Suba todos os arquivos do ZIP, incluindo cadastros_iniciais.enc. Em Environment do Render, adicione CADASTROS_SEED_KEY com o conteúdo do arquivo de chave separado (não suba a chave ao GitHub). Mantenha as outras variáveis. A primeira inicialização de cada banco importa os 356 registros sem sobrescrever conflitos. Reinícios com banco intacto não repetem a importação. Se o banco for apagado, a base original retorna; vendas, alterações, configurações e novos registros dependem de backup. Restaure backup completo somente quando o banco estiver vazio ou contendo a base inicial sem alterações. O banco e a chave não devem ser publicados. Homologação fiscal permanece inalterada.


## V8.2
Corrige referência a variáveis inexistentes na renderização do carrinho. Mantém a mesma chave CADASTROS_SEED_KEY e demais configurações.

## V8.3 — emissão de teste sem janelas repetitivas
Faça backup antes do deploy. Mantenha as variáveis existentes e a chave dos cadastros. Em Configurações, salve a série exclusiva de homologação e o próximo número disponível, conferidos no portal WLG. No Histórico, clique Emitir NFC-e teste: a tela mostra ambos os valores e exige confirmação de disponibilidade antes de transmitir. O próximo número avança junto da reserva local em transação SQLite; falhas de envio não são repetidas automaticamente. Confira o portal após qualquer resultado incerto e antes de cada envio, especialmente após reiniciar ou restaurar backup, pois o Render gratuito não garante persistência. Não use em produção. Para o primeiro teste, use venda fictícia sem nome/CPF/cliente e produto com tributação validada pelo contador. Nenhuma trava fiscal anterior foi removida.

## V8.4
Aceita também CST PIS/COFINS 99 no cenário de homologação sem destaque de contribuições, exclusivamente quando validado pelo contador. Envia base, alíquota e valor zero para esses grupos. Não amplia os demais cenários fiscais nem libera produção. Faça backup antes do deploy, preserve a chave dos cadastros e as credenciais WLG, restaure e confira a configuração e a numeração no portal antes do teste. A aceitação do payload pela WLG/SEFAZ ainda depende de teste remoto.
