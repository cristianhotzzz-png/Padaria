# Padaria Santo Antonio — 2.0

## Antes de qualquer deploy: preserve a versão 1
Se houver dados reais na versão anterior, pare temporariamente as vendas e exporte o JSON usando `exportar-v1.js` no console do navegador **do próprio site**, após entrar com a senha. Leia o script antes de executá-lo. Confira se todos os seis módulos foram exportados e guarde o arquivo localmente, fora do GitHub. O script não transmite dados a terceiros. Se a versão anterior já perdeu os dados por reinício, o exportador não pode recuperá-los. Não substitua a versão anterior até confirmar o backup.

## Banco permanente
Crie um projeto Supabase separado chamado Padaria Santo Antonio na organização de sua escolha. No painel Connect, copie a URI do **Session pooler (5432)**. Substitua o marcador da senha pela senha do banco (codifique caracteres especiais na URI). Nunca coloque a URI no GitHub, HTML ou chat. O servidor cria automaticamente `padaria_private.records`, com RLS e sem concessões aos papéis anon/authenticated. A aplicação usa uma conexão PostgreSQL privilegiada apenas no servidor. O projeto deve ser dedicado exclusivamente à padaria. Para produção, avalie usuário de banco com privilégios mínimos, verificação de certificado TLS e backups externos periódicos.

## Render
Runtime Python; branch do repositório atual; root directory em branco se app.py estiver na raiz; build `pip install -r requirements.txt`; start `gunicorn --workers 1 --threads 4 app:app`.
Environment: DATABASE_URL (URI do Session pooler); SECRET_KEY (aleatória, 32+ caracteres); ADMIN_PASSWORD (12+ caracteres); OPERATOR_PASSWORD (opcional, diferente da anterior, 12+ caracteres). Não altere as variáveis de outros sistemas. Se faltar banco ou segredo no Render, o servidor falha na inicialização em vez de gravar em disco temporário. Configure as variáveis antes de publicar o código, evitando redeploy até que tudo esteja pronto.

Substitua arquivos do repositório, sem criar pasta externa. Após o deploy, faça login administrativo. Em Backup, restaure o JSON da V1 antes de criar registros. A restauração só aceita banco vazio, preserva IDs e é transacional. Confira contagem, histórico e totais, exporte outro backup. Se o banco já tiver registros, não apague: será necessário procedimento de conciliação separado.

O administrador tem todos os módulos. O operador usa PDV, visão geral e histórico de vendas; pode consultar produtos e clientes via API para operar o caixa, mas não altera cadastros, notas, configurações ou backups. Senhas de papel compartilhadas, não contas individuais. Sessão de oito horas, cookies seguros no Render, limite simples de tentativas por processo. Não é uma auditoria completa de segurança.

## Validação
1. Faça login administrador, registre produto de teste e venda, confira total; teste alteração/exclusão do cadastro.
2. Faça login operador, teste PDV e verifique que cadastros/nota/backup não aparecem. A API deve devolver 403 para operações restritas.
3. Confirme banco permanente no painel e a presença dos registros no Supabase. Reinicie somente depois de backup; confira a persistência.
4. Teste uma prévia DANFE sem valor fiscal. Nenhuma transmissão SEFAZ, XML autorizado, NFC-e, tributação completa ou A1 nesta versão.

## Local
Python 3.11+, `pip install -r requirements.txt`. Defina ADMIN_PASSWORD e SECRET_KEY e execute `python app.py`. Sem DATABASE_URL e fora do Render, usa SQLite para testes. Use dados fictícios em testes. Sintaxe Python e JavaScript verificadas; execução e Postgres remoto ainda não testados no ambiente de geração.

# Versão 3.0 — piloto fiscal Focus NFe (substitui a parte fiscal da V2)

**Somente homologação**, endpoint fixo `https://homologacao.focusnfe.com.br`; sem emissão de produção, NFC-e ou cancelamento. Escolha técnica: API fiscal intermediária, com possíveis custos comerciais. Consulte condições antes de contratar. Não há assinatura direta local.

1. Faça backup administrativo da V2 e confirme o DATABASE_URL permanente. Mantenha o banco e as variáveis existentes. Se ainda estiver na V1, faça primeiro a migração descrita acima. Não use banco de outro negócio.
2. Crie conta na Focus NFe (https://app-v2.focusnfe.com.br/), cadastre o CNPJ real, IE, CRT=1 e certificado A1 válido com senha diretamente no painel do provedor. Confirme autorização/credenciamento da empresa para NF-e no PR e configure a série/numeração de homologação com o provedor. Não coloque A1 ou senha no GitHub, chat ou arquivos do projeto.
3. No Render > Environment, configure `FOCUS_NFE_TOKEN_HOMOLOG` com o token de **homologação** específico da empresa. Preserve DATABASE_URL, ADMIN_PASSWORD, OPERATOR_PASSWORD (opcional) e SECRET_KEY. Envie todos os arquivos da V3 ao repositório existente. Build igual; Start `gunicorn --workers 1 --threads 4 --timeout 60 app:app`. Não configure produção.
4. Em Configurações, salve razão social, CNPJ, IE, CEP, cidade, UF PR, logradouro, número e bairro. A série no cadastro é informativa; numeração e série são do provedor. Cadastre destinatário de teste apropriado (sem usar dados de terceiro sem autorização), com documento válido para homologação, endereço completo no PR, indicador IE 9 e consumidor final 1. Cadastre um produto com unidade, NCM, origem, CFOP, CSOSN, CST PIS e COFINS confirmados pelo contador, GTIN se houver.
5. Crie **novo rascunho** (rascunhos antigos não possuem os novos campos fiscais), selecione Dinheiro e clique Transmitir teste. A referência é salva antes da rede; não há reenvio automático. Clique Consultar SEFAZ após o envio. Quando autorizado, baixe DANFE de teste e XML. Em erro ou timeout, consulte a mesma referência; não faça nota substituta antes de confirmar o resultado com o provedor. Reprocessamento/rejeições exigem revisão manual nesta versão.

Limites: piloto de venda interna presencial no PR, destinatário não contribuinte consumidor final, sem frete, pagamento em dinheiro, CSOSN 102, CFOP 5101/5102 e CST PIS/COFINS 04/06/07/08/09/49 (49 somente cenário de base e alíquota zero confirmadas pelo contador). Não presumimos que todos os produtos de padaria se enquadrem. ST, crédito ICMS, benefícios, demais formas de pagamento, outros cenários, reforma tributária IBS/CBS, cancelamento, guarda autônoma dos XML/PDF e produção não estão validados/implementados. Downloads consultam o provedor; arquive localmente em local seguro. O PDV continua interno e não substitui documentação fiscal obrigatória. Antes de produção, validar tributação, obrigações de balcão, numeração, idempotência/reprocessamento, segurança, guarda fiscal e testes ponta a ponta.

Referências: https://doc.focusnfe.com.br/reference/emitir_nfe ; https://doc.focusnfe.com.br/reference/consultar_nfe ; https://doc.focusnfe.com.br/docs/como-cadastrar-uma-empresa ; https://campos.focusnfe.com.br/nfe_homologacao/NotaFiscalXML.html
