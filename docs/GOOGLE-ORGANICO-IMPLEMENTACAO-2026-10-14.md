# Busca orgânica — entrega de 14/10/2026

Os cinco passos foram implementados e publicados na versão 2.3.17. A validação pública confirmou 413 empresas ativas e 414 URLs no sitemap (home + empresas). O catálogo cresceu em relação às 412 empresas observadas no diagnóstico; a geração consulta os cadastros atuais.

## Comportamento publicado

1. HTTPS sem www é o domínio principal. HTTP e www redirecionam com 301, preservando caminho e parâmetros. As exceções de validação do provedor/ACME e os hosts de clientes foram preservados.
2. `/empresa/<slug>/` apresenta uma página própria de cada empresa ativa, com título, descrição, Open Graph e canonical individuais. O nome da empresa no cartão é um link HTML para essa página; o botão Ver dos destaques com subdomínio continua abrindo sua página paga. Nos demais cartões, Ver abre a nova página interna. Links antigos `/?empresa=<slug>` e `/?empresa=<id>` redirecionam com 301, preservando outros parâmetros. `/index.html` redireciona para a home; páginas de empresas sem barra final são normalizadas. Perfis inexistentes ou não ativos retornam 404 e noindex.
3. `/sitemap.xml` é gerado a cada requisição pelo Django, consultando somente empresas ativas. Uma publicação, suspensão ou exclusão altera automaticamente seu conteúdo. A URL enviada anteriormente ao Search Console permanece a mesma. O arquivo estático com apenas a home foi retirado da fonte; o Nginx atende o endpoint dinâmico.
4. A home entrega nomes, descrições, endereços e links no HTML inicial. Cada página de empresa entrega também descrição completa, serviços, endereço, contatos e horário cadastrados. Esse conteúdo é o mesmo para visitantes e rastreadores, sem distinção por user-agent. React substitui o conteúdo inicial pela apresentação interativa. Sem JavaScript, o conteúdo público permanece legível e navegável. O carregador reconhece o conteúdo de servidor e não encerra antes da inicialização do React.
5. Backoffice, anunciante, área do anunciante e Django admin recebem X-Robots-Tag `noindex, nofollow` e Cache-Control `no-store`. O HTML dos painéis React também contém meta robots. robots.txt permite rastrear esses painéis para ler noindex, mas bloqueia os caminhos internos de autenticação/gestão da API. Isso não substitui nem modifica autenticação e permissões.

As páginas pagas existentes por subdomínio continuam usando a aplicação dedicada. A página de Carmelo foi verificada em seu próprio host. O HTML de servidor desta entrega e o sitemap público concentram-se no domínio principal.

## Validação

- TypeScript, build Vite e Django system check concluídos.
- 109 testes de backend aprovados, incluindo oito testes de SEO: mudanças de cadastro/status refletidas imediatamente, ocultação de rascunhos, conteúdo escapado, redirecionamentos e número constante de consultas da listagem.
- 46 casos de regressão do portal validados em duas execuções: 40 aprovações iniciais; seis casos repetidos e aprovados depois de corrigir sincronização dos testes com o carregador e substituir o iframe externo do Google Maps por uma resposta de teste. Nenhum comportamento do produto foi alterado para contornar os testes.
- Navegador local contra Django e build reais: home, páginas individuais, HTML sem JavaScript, sitemap, redirecionamentos antigos, 404, noindex e login verificados. O banco local tinha três empresas ativas.
- Produção: sitemap comparado integralmente à lista pública de empresas; navegação pelo cartão, recarregamento, metadados de servidor/React, ausência de canonical duplicado, largura móvel, HTML sem JavaScript, aliases de domínio, saúde da API, login do backoffice e subdomínio pago verificados. Nenhum erro JavaScript capturado.

Evidências: `docs/records/2026-10-14-organic-search/local-verification.json`, `production-verification.json`, screenshots e registros de publicação. Scripts: `deployment/verify_organic_search.cjs` e `deployment/publish_organic_search_v2.py`.

## Publicação e reversão

A publicação usou as identidades SSH e o publicador de frontend já empregados pelo projeto. Assets foram instalados antes do index, nos dois destinos. O backend recebeu apenas o novo módulo público, suas três templates, as rotas e uma entrada de middleware. As configurações de produção não foram substituídas pelas configurações locais: a entrada de middleware foi acrescentada ao arquivo existente. No Nginx, somente os snippets de propriedade da aplicação foram atualizados/adicionados; os arquivos gerados pelo provedor, certificados e ambiente foram preservados.

Não houve migração nem alteração de cadastros pelo release. As visitas do navegador passam pelo rastreamento normal de visualizações já existente no produto.

Backups:

- Backend: `/home/gca-backend/organic-search-v2-qq4lc6ax`.
- Frontend no backend: `/home/gca-backend/frontend-071dc7b74e7e-hc19897m`.
- Frontend público: `/home/app33/frontend-071dc7b74e7e-sgfslej9`.
- Nginx: `/home/app33/organic-search-v2-47hjew5j`.

Para reverter, executar `python deployment/publish_organic_search_v2.py --rollback` a partir do projeto usando as mesmas identidades SSH. A rotina restaura snippets, frontend e backend nessa ordem e recarrega os serviços. Antes de restaurar cada conjunto, verifica os hashes atuais e interrompe se detectar alterações posteriores, exigindo revisão para preservá-las. `previous.json` de cada backup registra quais arquivos existiam. Nenhum banco deve ser restaurado para reverter este release.

Na primeira tentativa, o preflight encontrou um arquivo TLS do provedor sem permissão de leitura; nenhuma alteração havia sido aplicada. A verificação passou a limitar os hashes aos arquivos legíveis. Certificados não foram alterados.

## Acompanhamento pelo Google

O responsável informou que a propriedade está verificada e o sitemap foi enviado. A publicação foi confirmada tecnicamente; indexação, canonical selecionado pelo Google, impressões e cliques ainda precisam ser conferidos no Search Console quando o acesso Completo chegar. Não é necessário criar outro TXT ou outra URL de sitemap para esta entrega.

Referências oficiais: https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics ; https://developers.google.com/search/docs/crawling-indexing/block-indexing ; https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
