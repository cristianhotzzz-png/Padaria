# Padaria Santo Antônio 9.3 — SEFAZ-PR em homologação

Versão de desenvolvimento para testes, sem validade fiscal. Sem emissão em produção. Continue emitindo vendas reais pelo MarketUP. Esta versão não sincroniza com ele. Os dados históricos do WLG e os validadores em wlg.py foram preservados, mas não há conexão com o antigo emissor.

## Instalação
1. Exporte o backup JSON atual antes de qualquer deploy. Guarde em local protegido. Prefira um serviço de teste separado com banco próprio. O SQLite temporário pode perder registros e reservas a cada reinício. Nunca reutilize números sem consultar as tentativas anteriores.
2. Extraia o projeto em repositório privado. Preserve CADASTROS_SEED_KEY, ADMIN_PASSWORD e, se usado, OPERATOR_PASSWORD. DB_PATH deve apontar para o banco de teste. Não inclua segredos, backups ou certificados no repositório. As variáveis WLG não são usadas.
3. Python 3.12. Build `pip install -r requirements.txt`. Início `gunicorn --workers 1 --threads 4 --timeout 60 app:app`. Testes locais em ambiente isolado com `python -m unittest discover`.
4. Configure os segredos no servidor. Para usar o A1 localmente, SEFAZ_PFX_PATH recebe o caminho do arquivo .pfx no servidor. Alternativamente, defina SEFAZ_PFX_BASE64 com os bytes do certificado em Base64. No PowerShell do computador com o arquivo, copie com `[Convert]::ToBase64String([IO.File]::ReadAllBytes('C:\pasta\certificado.pfx')) | Set-Clipboard`. Cole apenas no campo secreto do servidor autorizado e limpe a área de transferência. Base64 não protege o certificado. SEFAZ_PFX_PASSWORD recebe a senha. O A1 deve ser RSA, válido e conter o CNPJ do emitente no nome comum. Para uma cadeia confiável adicional, SEFAZ_CA_FILE aponta para arquivo PEM confiável. Não desative TLS.
5. Em Configurações confira o emitente, salve e use Testar conexão NFC-e ou NF-e. O retorno 107 indica serviço em operação, sem autorizar documento. Em caso de falha, confira certificado, cadeia e acesso à SEFAZ-PR.
6. Para montar documentos, configure RT_CNPJ (14 dígitos), RT_NOME (contato), RT_EMAIL e RT_FONE (DDD e número) do responsável técnico real do sistema. Para NF-e 55 também RT_ID_CSRT e RT_CSRT do fornecedor deste software cadastrado no PR. Não use dados de outro emissor nem substitua CSRT pelo CSC. NFC-e online usa QR Code v3. Confira o cadastro do sistema próprio com a Receita Estadual.
7. Confira com o contador os campos fiscais da empresa e itens antes de confirmar. Use séries e próximos números disponíveis de homologação separados por modelo. Campos de produção antigos são ignorados. Escopo herdado de venda presencial interna no Paraná, consumidor final, CRT 1, normal_sn, dinheiro ou Pix não integrado. CFOP/CSOSN 5101/102, 5102/102 ou 5405/500. PIS e COFINS sem destaque nos cenários suportados. Não altere a tributação para contornar bloqueios.
8. Marque Registro de teste no PDV (65, sem identificação) ou na solicitação de NF-e (55, cliente fictício marcado para teste). Abra os detalhes como administrador, confira a venda e clique em Testar na SEFAZ-PR. A confirmação reserva o número e transmite o XML assinado. Consulte a chave se não houver retorno. Em rejeição ou dúvida, confira o motivo e a situação na SEFAZ antes de novas ações. Não há reenvio automático, cancelamento, inutilização, contingência, DANFE ou tratamento de lote assíncrono. Guarde o XML de teste após protocolo e exporte backup atualizado.
9. WhatsApp Web abre um resumo para envio manual. Impressões internas e resumos não são documentos fiscais. Não envie testes a clientes.

## Referências
https://sped.fazenda.pr.gov.br/NFe/Pagina/CSRT
https://sped.fazenda.pr.gov.br/NFCe/Pagina/Web-Services-NFC-e
https://sped.fazenda.pr.gov.br/NFe/Pagina/Enderecos-dos-ambientes-de-homologacao-e-producao-Versao-400

Testes locais usam certificado temporário e respostas simuladas. A autorização no ambiente estadual, a cadeia TLS do servidor e a compatibilidade com as regras vigentes ainda precisam ser verificadas. Os esquemas locais vêm do nfelib 3.4.0.
