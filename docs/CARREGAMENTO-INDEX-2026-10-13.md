# Carregamento inicial — 13/10/2026

A index apresenta uma tela com a marca do guia, indicador animado e “Carregando página…” desde a leitura do HTML, antes da inicialização do React. O conteúdo só é liberado quando a aplicação renderiza e conclui o carregamento inicial dos dados, aguardando também fontes e imagens visíveis na primeira tela. Imagens de outras partes do catálogo continuam com carregamento sob demanda.

A espera por fontes/imagens tem limite de oito segundos depois da renderização dos dados. Se a aplicação não inicializar ou uma requisição não concluir em trinta segundos, a tela oferece “Recarregar página”. Falhas de API que a aplicação já trata liberam sua mensagem de erro e o botão de nova tentativa. Sem JavaScript, o loader fica oculto e a orientação existente permanece disponível. A animação respeita a preferência por movimento reduzido.

O HTML, `assets/page-loading.css` e `assets/page-loading.js` foram publicados na aplicação app33 com backup e substituição atômica. Bundles ativos, backend, configurações, banco, robots.txt e sitemap.xml foram preservados. TypeScript, build Vite e verificação de sintaxe JavaScript concluídos.

Scripts: `deployment/prepare_page_loading.py`, `deployment/publish_page_loading.py`, `deployment/verify_page_loading.cjs`. Evidências em `docs/records/2026-10-13-page-loading/`.

Verificação em produção: loader visível com scripts e API artificialmente atrasados no navegador; catálogo liberado com 408 cartões; login do backoffice disponível após o carregamento; falha de API simulada apresentou nova tentativa. Sem JavaScript, confirmado o conteúdo alternativo com loader oculto. A simulação só interceptou requisições do navegador de teste, sem alterar o servidor.

Backup: `/home/app33/organic-search-b9t65pvg`. Para reverter, revisar alterações posteriores e restaurar index.html; remover ou restaurar os dois assets conforme `previous.json`, sem alterar dados ou outras configurações da hospedagem.
