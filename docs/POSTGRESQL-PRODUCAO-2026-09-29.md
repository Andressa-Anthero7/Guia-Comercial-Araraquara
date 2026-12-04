# PostgreSQL em produção — 29/09/2026

Migração concluída em 29/09/2026, aproximadamente 23h35 (Brasília). A API em produção está usando PostgreSQL 14.24, com todas as migrações aplicadas. A conexão foi confirmada no processo web durante a troca e novamente pelo Django após a reabertura.

## Dados e validação

- Transferidos 118 registros, com igualdade integral entre as exportações normalizadas da cópia SQLite e do PostgreSQL. Preservados IDs, relacionamentos, hashes de senha e sessões. Permissões e tipos de conteúdo foram recriados pelo Django e referenciados por chaves naturais.
- Incluem 7 empresas, 12 perfis de anunciante, 5 usuários, 34 sessões, 2 registros de e-mail transacional e 2 assinaturas push. Não havia cupons ou vouchers na origem.
- Gravações suspensas durante a cópia final; tarefas de e-mail e faturamento bloqueadas pelo mecanismo de lock existente. Sinais de importação desativados para não gerar notificações ou envios durante a carga.
- 100 testes de backend aprovados localmente (SQLite). Esses testes não representam uma execução integral da suíte sobre PostgreSQL.
- Em produção, login dos anunciantes `alcantara.barbearia` e `m.espetinhos`, abertura dos cupons e prévia com quantidade aprovados no navegador em 1440, 390 e 320 px. Rascunhos descartados sem publicação.
- Página inicial e acesso direto à tela do backoffice aprovados nas três larguras, sem erros JavaScript.
- Nenhuma migração pendente; manutenção removida. E-mail e faturamento continuam agendados.

## Configuração e cópias

A URL fica no `.env` privado da hospedagem, fora da raiz pública. `project/database_config.py` permite que o processo web e os comandos usem a mesma configuração. Credenciais não constam neste documento nem nos arquivos versionados. O `DEBUG` continua como estava, para a etapa final solicitada pelo responsável.

Cópia anterior à troca, com SQLite íntegro, configuração e exportações privadas:

`/home/gca-backend/deploy-backups/postgres-cutover-rniajilw`

Primeiro backup PostgreSQL (formato custom, 2.674.336 bytes):

`/home/gca-backend/deploy-backups/postgresql-periodic/postgres-20260930T023527236258Z.dump`

Backup diário atualizado para `operations/backup_postgresql.py`, às 03h30 no horário configurado no servidor, retenção de 30 arquivos. O comando `pg_restore --list` confirmou que o arquivo pode ser lido. Os backups SQLite anteriores foram preservados.

**Limite da validação do backup:** a conta PostgreSQL não tem permissão para criar outro banco. Portanto, restauração completa em banco isolado e cópia externa continuam pendentes; leitura do arquivo não equivale a um teste completo de recuperação.

O publicador `deployment/publish_coupon_redemption.py`, também usado pela publicação de quantidade, foi adaptado para fazer backup do banco ativo (PostgreSQL ou SQLite) antes de novas migrações.

## Recuperação

Antes da reabertura, a rotina estava preparada para restaurar a configuração SQLite automaticamente em caso de falha. Depois da reabertura, não se deve apontar a aplicação para o SQLite antigo: novas gravações estão no PostgreSQL. Uma recuperação posterior precisa preservar essas gravações e ser feita em janela de manutenção, com backup atualizado e validação dos dados.

Os scripts `deployment/migrate_postgresql.py` e `deployment/migrate_postgresql_worker.py` são de migração inicial e recusam um PostgreSQL já preenchido. Não devem ser usados para republicação cotidiana.
