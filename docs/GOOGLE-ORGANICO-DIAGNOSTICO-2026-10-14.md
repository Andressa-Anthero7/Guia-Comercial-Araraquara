# Diagnóstico de busca orgânica — 14/10/2026

Auditoria do código local, navegador local e endpoints públicos de produção. Evidências em `records/2026-10-14-organic-search-audit/verification.json`; script reutilizável: `deployment/audit_organic_search.cjs`. Nenhuma alteração funcional ou publicação foi realizada nesta etapa de diagnóstico.

O frontend local foi servido pelo Vite em 127.0.0.1:3000, com chamadas à API pública de produção intermediadas pelo teste. Portanto, a comparação confirma o comportamento do frontend local com dados reais; não valida uma instalação local independente do backend. Service workers desativados no contexto de auditoria. TypeScript (`npm run lint`) passou.

## Evidências

| Item | Local | Produção |
| --- | --- | --- |
| Página principal | 200, título e descrição configurados | 200, mesmo título e descrição |
| Catálogo renderizado | 412 cartões, sem erros JavaScript | 412 cartões, sem erros JavaScript |
| robots.txt | 200, referencia sitemap e bloqueia áreas administrativas | Igual |
| sitemap.xml | 200, somente página principal | Igual |
| Canonical | Ausente | Ausente |
| JSON-LD | Ausente | Ausente |
| Catálogo no HTML inicial | Raiz vazia, depende de JavaScript | Igual |
| Links internos para perfis (`empresa=` ou `/empresa/`) | Nenhum encontrado | Nenhum encontrado |
| Rota inexistente testada | 200 pelo fallback Vite | 404 e HTML com noindex |
| HTML de /backoffice | Sem noindex ou X-Robots-Tag | Sem noindex ou X-Robots-Tag |

Em produção, HTTP redireciona com 301 para HTTPS. Entretanto, `https://www.guiacomararaquara.com.br/` retorna 200 sem redirecionamento para o domínio sem www. A ausência de canonical deixa a preferência entre esses hosts sem indicação explícita por essa tag.

O perfil público amostrado `/?empresa=100-racoes-pet-shop` abre a empresa, mas conserva título e descrição gerais, sem canonical e sem dados estruturados. A existência desse parâmetro não é prova de indexação individual.

Consulta DNS confirmou TXT de verificação Google presente. Isso não confirma propriedade verificada na conta, sitemap enviado, páginas indexadas ou desempenho de busca. Esses estados devem ser conferidos no Search Console do responsável. A busca pública realizada nesta auditoria não forneceu evidência suficiente para concluir indexação ou ausência dela.

## Decisões propostas, em ordem

1. Confirmar no Search Console a propriedade de domínio, envio do sitemap e inspeção da página principal.
2. Adotar o domínio HTTPS sem www como referência, coerente com sitemap atual e registro anterior; consolidar aliases e definir canonical por página. Evitar canonical global para a home em páginas de empresas.
3. Definir páginas públicas próprias para empresas ativas, com links HTML rastreáveis, título, descrição e canonical individuais. Recomenda-se `/empresa/<slug>/`, preservando compatibilidade com links existentes `?empresa=`. Essa mudança exige revisar a lista de rotas permitidas no Nginx, que atualmente rejeita caminhos novos.
4. Entregar conteúdo público no HTML inicial, via renderização no servidor ou pré-renderização com atualização sincronizada ao cadastro. Um snapshot manual sem atualização não atende adequadamente ao catálogo. Google renderiza JavaScript; a dependência atual é uma limitação operacional, não prova de impossibilidade de indexação.
5. Gerar sitemap automaticamente a partir das URLs públicas canônicas; excluir cadastros inativos e áreas de gestão. Planejar noindex administrativo com rastreamento permitido onde necessário para o Google ler a regra. robots.txt sozinho não garante exclusão do índice.
6. Acrescentar dados estruturados coerentes com conteúdo visível e dados reais. Medir indexação, impressões, cliques e consultas no Search Console após publicação.

Manter inicialmente o domínio principal como escopo, conforme registro de 13/10. Subdomínios pagos demandam auditoria própria antes de consolidar suas URLs ou ampliar o sitemap.

Implementações concluídas deverão seguir o procedimento de publicação autorizado em AGENTS.md: validar, preservar dados/configuração, manter reversão e verificar produção.

Referências oficiais: https://developers.google.com/search/docs/fundamentals/get-started-developers ; https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics ; https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls ; https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
