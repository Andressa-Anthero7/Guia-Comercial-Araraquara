# Backoffice — lentidão e erro 502

Em 13/10/2026, os logs de produção mostraram repetidas respostas de `/api/backoffice/businesses/` com 62.874.351 bytes e duração de aproximadamente 6–12 segundos, incluindo conexões interrompidas. As imagens Base64 de todas as empresas eram transferidas no JSON. O servidor também reiniciou durante a investigação; não foi possível confirmar a causa desse reinício nem correlacionar cada 502 com ele.

A correção entrega capa, logo e galeria por endpoints autenticados, com cache privado e URLs versionadas. URLs de prévia reenviadas em uma edição são resolvidas para os arquivos originais daquele cadastro antes da validação, evitando referências circulares e preservando as imagens. Avaliações aprovadas e contratos/benefícios são carregados em lote para a lista administrativa.

Validação: 30 testes passaram, incluindo payload compacto, acesso às imagens de rascunhos restrito a administradores, edição preservando os arquivos originais, remoção explícita e quantidade constante de consultas com mais empresas. Check Django de produção sem problemas.

Medição no servidor: 407 empresas, resposta de 813.265 bytes, 5 consultas, aproximadamente 1,5 segundo. Teste externo autenticado: três respostas HTTP 200 em 2,956, 1,383 e 1,341 segundos; a última listagem já tinha um novo cadastro criado durante o teste e 815.692 bytes. Imagem HTTP 200, image/webp. Painel completo carregou em 11,056 segundos no teste inicial, sem erro JavaScript nem respostas 5xx nas chamadas administrativas. O tempo total do painel inclui assets e outros recursos; não equivale à duração da listagem. A sessão temporária de validação foi removida ao final.

Publicação limitada a `core/serializers.py`, `core/views.py` e `core/benefits.py`, preservando a versão de produção fora das classes alteradas. Alterações locais de eventos não foram incluídas. Sem migração ou alteração de banco/configuração. Recarregamento controlado do uWSGI após conferência do processo mestre. Evidências: `docs/records/2026-10-13-backoffice-performance/`.

Backup: `/home/gca-backend/backoffice-performance-awbjh1dh`. Para reverter, revisar alterações posteriores, restaurar os três arquivos `core` do backup, executar o check e recarregar o mestre uWSGI validando UID e comando. Não restaurar banco sobre cadastros posteriores.

Scripts: `deployment/publish_backoffice_performance.py`, `deployment/verify_backoffice_performance.py` e `deployment/verify_backoffice_performance.cjs`.
