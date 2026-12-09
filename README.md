# Padaria Santo Antonio — V5.0 SQLite

PDV, cadastros e solicitações internas de NF-e (emissão externa manual). Não depende de Supabase, PostgreSQL, pooler ou Focus NFe. Não transmite documentos fiscais e não gera DANFE oficial.

## Atualizar no Render
1. Preserve o banco antigo. Se tiver backup JSON da V4, guarde-o. Se o site antigo não abrir, use `exportar-banco-anterior.sql` no SQL Editor do projeto antigo para obter o conteúdo de um backup compatível; copie somente o valor JSON da célula e salve em um arquivo .json. Não exclua o Supabase. Sem esse backup, a V5 inicia com um banco SQLite vazio.
2. Extraia o ZIP e substitua app.py, requirements.txt, templates/index.html e README.md no GitHub. Não publique bancos de dados, backups, senhas ou certificados no repositório.
3. No Render > Environment, mantenha ADMIN_PASSWORD (8+ caracteres, preferencialmente 16+ aleatórios) e, opcionalmente, OPERATOR_PASSWORD (diferente, 8+ caracteres). Troque as senhas anteriormente expostas. Remova DATABASE_URL, FOCUS_NFE_TOKEN_HOMOLOG e SECRET_KEY, se presentes. A sessão usa chave aleatória interna e expira quando o processo reinicia; mantenha um único worker. Sem OPERATOR_PASSWORD, só existe acesso de administrador.
4. Build Command: `pip install -r requirements.txt`
5. Start Command: `gunicorn --workers 1 --threads 4 --timeout 60 app:app`
6. Para testes no plano gratuito, remova DB_PATH (arquivo padaria.db no diretório do servidor). O Render pode apagar o arquivo ao reiniciar, suspender ou publicar. Não use com dados reais nessa configuração.
7. Para uso comercial, selecione um plano pago, adicione um disco persistente montado em `/var/data`, e defina DB_PATH como `/var/data/padaria.db`. O custo é informado no painel antes da contratação. Configure isso antes de restaurar o backup.
8. Publique o commit atualizado. Abra o site, confirme V5.0 SQLite na tela de login, entre como administrador e restaure o backup em um banco vazio (aba Backup). A restauração não sobrescreve registros existentes. Verifique os cadastros e solicitações, teste o PDV e exporte um novo backup. Em um disco persistente, teste também um reinício e confira os registros.

## Operação
Funcionárias entram com OPERATOR_PASSWORD (quando configurada), registram vendas, cadastram clientes e solicitam NF-e. Administrador entra com ADMIN_PASSWORD, gerencia cadastros, fila, backups e registra número/série/chave da NF-e depois de emiti-la no emissor externo autorizado. Impressões do sistema não têm valor fiscal; a solicitação não substitui a emissão no momento legalmente exigido. Consulte o contador sobre tributação e procedimento fiscal. A solicitação de nota não cria uma venda no PDV automaticamente.

## Execução local
Python 3.10+ com SQLite 3.35+; instale requirements.txt, defina ADMIN_PASSWORD e opcionalmente OPERATOR_PASSWORD, execute `python app.py`. Abra http://localhost:8000. Use um único processo. Para testes do aplicativo execute `python -m unittest -v test_manual.py`.
