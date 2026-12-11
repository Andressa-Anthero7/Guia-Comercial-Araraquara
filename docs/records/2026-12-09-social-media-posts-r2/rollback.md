# Reversão: publicações de mídias sociais

O backup PostgreSQL está em `/home/gca-backend/deploy-backups/social-media-posts-2026-12-09-r2/postgres-20261209T171516Z.dump` e foi validado com `pg_restore --list`.

Para reverter somente o código, restaure os arquivos `core/social_media.py`, `core/models.py`, `core/urls.py` e `core/organic_search.py` do backup `gca-backend-files-of77dntm`. Restaure `backoffice_frontend/index.html` e os assets do backup `gca-backend-files-0lw_vjze`. No app33, restaure `index.html` e remova os assets `social-media-posts-v1.js` e `social-media-posts-v1.css` de acordo com o backup `app33-files-_y0ep03c`. Depois envie SIGHUP ao master uWSGI da conta `gca-backend`.

As migrações `0030_social_media_share_text` e `0031_social_media_post` são aditivas. Mantenha seus arquivos e tabelas durante a reversão do código; não restaure o dump PostgreSQL sobre a produção ativa, pois isso apagaria atividade posterior ao backup.
