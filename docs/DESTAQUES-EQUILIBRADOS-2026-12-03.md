# Rotacao equilibrada dos anunciantes em destaque

O diretório público entrega no máximo três anunciantes em destaque por visita.
O lote é escolhido entre os anunciantes elegíveis com menos alocações nos últimos
30 dias; empates recebem desempate aleatório. A escolha permanece igual durante
a paginação e uma nova visita recebe outro token e pode receber outro lote.
O carrossel navega pelos três cards já carregados, sem fazer uma chamada ao host
a cada troca de card.

O contador mede **oportunidades alocadas pelo diretório**, não garante que cada
card tenha entrado na área visível da tela. Ele é separado das métricas de visita
ao perfil, agregado por anunciante e dia, e não armazena identificadores de
visitantes nem depende do consentimento de analytics.

Validação local: `npm run lint`, `npm run build`, `python manage.py makemigrations
--check --dry-run` e os 17 testes de `core.test_public_portal` passaram.

Verificação de produção: o site e o script retornam HTTP 200; a API entrega três
destaques, mantém o lote entre páginas e seleciona outro lote na visita seguinte.
O navegador não registrou erros JavaScript. Evidência em
`output/featured-balance-2026-12-03/production-verification.json`.

Publicação estreita: `python deployment/publish_featured_balance.py`.
O script de site está em
`frontend/public/assets/featured-balanced-rotation-v1.js`. A API adicionou a
migração `0028_featured_directory_rotation`.

Backups da publicação:

- Site principal: `/home/app33/deploy-backups/featured-balance-static-5z0qcl5q`
- Site do backend: `/home/gca-backend/deploy-backups/featured-balance-static-i98hikqb`
- Código da API e dump PostgreSQL:
  `/home/gca-backend/deploy-backups/featured-balance-api-zhq_zqqc`

Para reverter, executar `manage.py migrate core 0027 --noinput` no ambiente de
produção, restaurar `core/models.py` e `core/views.py` do backup da API e remover
`core/migrations/0028_featured_directory_rotation.py`. Restaurar também o
`index.html` de cada backup estático; remover o asset novo, pois ele não existia
antes desta publicação. Depois, validar `manage.py check` e recarregar o uWSGI.
O dump PostgreSQL preserva uma cópia anterior à migração.
