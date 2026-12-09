# Padaria Santo Antonio — V4.0 (emissão externa manual)

Sistema interno de PDV, cadastros e solicitações de NF-e modelo 55. Não emite, transmite, cancela, consulta ou valida NF-e na SEFAZ. Não contém integração Focus NFe. Não gera DANFE oficial. As impressões internas são marcadas SEM VALOR FISCAL.

## Atualização da V2/V3 no Render
1. Antes de alterar o repositório, guarde o backup JSON do sistema e, se possível, um backup do banco. Se o site estiver indisponível, preserve o banco Supabase existente, não o exclua e não restaure em cima de registros existentes.
2. Extraia este ZIP e substitua app.py, templates/index.html, requirements.txt e README.md no repositório. Inclua os demais arquivos se desejar. fiscal.py e test_fiscal.py antigos podem ser removidos, pois não são utilizados.
3. Mantenha o mesmo DATABASE_URL (PostgreSQL, Session pooler do projeto correto), SECRET_KEY, ADMIN_PASSWORD e OPERATOR_PASSWORD; as senhas devem ter 12+ caracteres e ser diferentes, SECRET_KEY deve ter 32+ caracteres. Rotacione os segredos que já tenham sido compartilhados. O token FOCUS_NFE_TOKEN_HOMOLOG pode ser removido. Nenhuma credencial deve ser enviada ao GitHub.
4. Build Command: `pip install -r requirements.txt`. Start Command: `gunicorn --workers 1 --threads 4 --timeout 60 app:app`.
5. Publique pelo deploy automático ou Manual Deploy > Deploy latest commit. Reabra o site com Ctrl+F5.

A V4 utiliza a mesma tabela padaria_private.records e os mesmos tipos de registros das versões V2/V3. Nenhum script de exclusão ou migração destrutiva é executado na inicialização. Rascunhos antigos, inclusive os de homologação, são apresentados como solicitações pendentes; metadados históricos ficam armazenados. Confira os pedidos antigos antes de emitir, para evitar notas duplicadas. A versão continua exigindo banco permanente no Render. Corrija a conexão PostgreSQL se houver erro de autenticação; remover a Focus NFe não corrige esse erro.

## Operador
- Entrar com OPERATOR_PASSWORD.
- Cadastrar novos clientes, consultar os existentes, fazer vendas no PDV e criar solicitações de NF-e com destinatário, produtos, quantidades, pagamento e observações opcionais.
- Consultar a fila e imprimir a solicitação interna. Sem edição/exclusão de cadastros, emissão oficial ou confirmação administrativa.

## Administrador
- Consultar fila e filtrar pendentes, emissões informadas e canceladas.
- Abrir a solicitação com dados do cliente e itens, inclusive dados fiscais registrados na época da solicitação.
- Emitir a nota pelo emissor autorizado da empresa, respeitando o momento legal de emissão. Confirmar classificação fiscal e procedimentos com a contabilidade.
- Somente após autorização oficial, clicar em Registrar emissão e preencher número, série e, opcionalmente, chave de 44 dígitos. A marcação é manual, não representa verificação automática pela SEFAZ. O sistema impede registro repetido de número/série ou chave nas solicitações concluídas.
- Cancelar/reabrir apenas solicitações internas pendentes/canceladas. Isso não altera documentos fiscais oficiais.
- Guardar XML e DANFE oficiais no emissor externo conforme obrigações legais.
- Solicitar nota não registra uma nova venda no PDV automaticamente: se a venda ainda não estiver registrada, registre-a uma única vez no PDV.

## Teste local
Com Python e as dependências instaladas, defina ADMIN_PASSWORD e OPERATOR_PASSWORD fortes e distintos. Sem RENDER e DATABASE_URL, o aplicativo utiliza SQLite local. Execute `python app.py` e abra http://localhost:8000. Não use SQLite efêmero em produção.

Teste de fluxo: `python -m unittest -v test_manual.py` (usa SQLite temporário). Antes do uso real, teste também com o PostgreSQL de homologação/produção adequado e confirme persistência, permissões e backups.
