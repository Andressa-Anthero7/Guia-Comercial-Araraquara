# Eventos com uploads — 13/10/2026

A implementação local de eventos foi publicada no backend e nos dois destinos de frontend: app33 e backoffice_frontend da API. O cadastro permite upload da capa, até três imagens adicionais, endereço detalhado e link de ingresso/reserva/WhatsApp. A galeria e o endereço são exibidos na seção pública de eventos.

As imagens são validadas e entregues em rotas separadas do JSON. No backoffice, essas rotas exigem acesso administrativo, inclusive para rascunhos. URLs de prévia reenviadas na edição são resolvidas para os dados originais, preservando as imagens e evitando referências circulares. As rotas públicas respeitam a publicação do evento. O limite de três imagens adicionais é aplicado na interface e na API.

Validação local: 32 testes backend passaram, sem divergência entre modelos e migrações. TypeScript e build Vite concluídos. Teste Playwright do formulário confirmou upload da capa, três imagens adicionais, botão de inclusão desabilitado no limite e envio dos arquivos no cadastro.

Validação em produção: criação pelo formulário real retornou HTTP 201; capa e três imagens persistiram e responderam como imagens; rascunho não ficou acessível ao público; nenhum erro JavaScript observado. O rascunho e a sessão temporária de validação foram removidos. A listagem administrativa de empresas continuou compacta, HTTP 200, cinco consultas e aproximadamente um segundo no servidor (409 cadastros naquele momento).

As migrações 0021, 0022 e 0023 foram aplicadas usando o procedimento existente do projeto, com backup PostgreSQL verificado antes da instalação, baseline dos arquivos, check Django e recarga controlada do uWSGI. Configurações da hospedagem preservadas. Migrações adicionam campos e ampliam o campo da capa; não substituem cadastros existentes.

Backups:

- Backend: `/home/gca-backend/frontend-26eae90e4d62-9lw9q5yi`.
- Banco: `/home/gca-backend/frontend-26eae90e4d62-9lw9q5yi/postgres-20261013T201312620582Z.dump`.
- Frontend da API: `/home/gca-backend/frontend-e482226fd9f3-cl2_1ex3`.
- Frontend público: `/home/app33/frontend-e482226fd9f3-3j571rd1`.

Para reverter, revisar alterações posteriores e restaurar os arquivos conforme manifests/previous.json dos backups. Preservar os assets anteriores e os campos adicionados, compatíveis com a versão anterior. Não restaurar o banco sobre cadastros novos, nem remover colunas com imagens já enviadas.

O loading da index, metadados de busca, robots.txt e sitemap.xml permanecem no build publicado. Evidências em `docs/records/2026-10-13-event-uploads/`; scripts `deployment/publish_event_uploads.py`, `deployment/verify_event_uploads.py` e `deployment/verify_event_uploads.cjs`.
