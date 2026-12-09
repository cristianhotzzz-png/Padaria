-- Somente leitura. Execute no SQL Editor do projeto antigo.
-- Copie o valor JSON completo da célula backup_json e salve como arquivo .json.
-- Não execute em outro projeto. Não compartilhe o backup publicamente.
SELECT json_build_object(
  'format', 'padaria-santo-antonio-backup',
  'version', 1,
  'records', COALESCE(json_agg(json_build_object(
    'kind', kind, 'id', id, 'data', data::json
  ) ORDER BY id), '[]'::json)
)::text AS backup_json
FROM padaria_private.records;
