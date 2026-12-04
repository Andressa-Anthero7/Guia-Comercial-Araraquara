# Eventos em URL propria

Eventos separados da pagina inicial em https://guiacomararaquara.com.br/eventos/.
Menu desktop, menu mobile e rodape abrem a nova pagina. Links antigos /#eventos
redirecionam. A pagina mantem salvamento de interesse no navegador, estado vazio,
erro e repeticao de carga. HTML do servidor inclui somente eventos publicados,
com escape de conteudo, canonical proprio e entrada no sitemap.

Validacao: TypeScript, build Vite, testes Playwright de eventos e testes Django
core.test_organic_search. Verificacao de producao registrada em
records/2026-10-15-events-page-v2/verification.json.

Publicacao: python deployment/publish_events_page.py.
Reversao: python deployment/publish_events_page.py --rollback.
O publicador preserva backups dos arquivos alterados e configuracoes da hospedagem;
nao executa migracoes nem altera os dados do catalogo.

A primeira tentativa foi revertida automaticamente ao detectar falha em link
antigo na mesma pagina. A versao v2 corrige hashchange e preserva os registros
da primeira tentativa para auditoria.
