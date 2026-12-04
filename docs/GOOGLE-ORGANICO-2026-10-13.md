# Google orgânico — 13/10/2026

Escopo definido pelo responsável: priorizar o domínio principal `guiacomararaquara.com.br`; subdomínios de clientes pagos ficam para depois.

O TXT `google-site-verification=KrbIz-EZgKYvZu885C1xc30AHaiR8BZ` foi confirmado no DNS público e diretamente nos servidores ns1.cloudez.io e ns5.cloudez.io. O SPF permanece publicado. O agente não alterou o DNS nesta entrega.

Publicados em produção: título e descrição do guia, metadados de compartilhamento, conteúdo inicial legível antes da execução do React, robots.txt com referência ao sitemap e sitemap.xml contendo a página principal. As áreas administrativas não são sugeridas para rastreamento. A API e os assets necessários à renderização continuam acessíveis ao rastreador.

O sitemap contém somente o domínio principal. Esta entrega não cria páginas independentes para os perfis abertos por `?empresa=`, nem confirma a indexação individual de anunciantes.

Validação: TypeScript e build Vite concluídos; navegador em produção confirmou HTTP 200, metadados novos, 407 cartões e ausência de erros JavaScript. Robots e sitemap respondem HTTP 200 com tipos text/plain e text/xml. Os bundles da aplicação em produção foram preservados: apenas os três arquivos de descoberta/HTML foram publicados.

Procedimento: `deployment/prepare_organic_search.py` mantém os arquivos fonte; `deployment/publish_organic_search.py` aplica a mudança ao HTML ativo com cópia de segurança, substituição atômica e reversão em caso de falha. Evidências em `docs/records/2026-10-13-organic-search/`.

Backup: `/home/app33/organic-search-mnnwt3e_`. Para reverter, consultar `previous.json`, restaurar index.html do backup e restaurar ou remover robots.txt e sitemap.xml conforme sua existência anterior, revisando alterações posteriores. Banco e configurações da hospedagem não foram alterados.

Passos que dependem da conta Google do responsável: verificar a propriedade de domínio `guiacomararaquara.com.br`, enviar `https://guiacomararaquara.com.br/sitemap.xml`, inspecionar `https://guiacomararaquara.com.br/` e solicitar indexação. A publicação técnica e o TXT não comprovam que a conta concluiu a verificação nem que o Google indexou o site. Indexação e posição orgânica não são garantidas pelo Google.

Referência: https://developers.google.com/search/docs/essentials/technical

## Ajuste do texto antes do carregamento

O responsável observou o conteúdo inicial aparecendo brevemente antes da aplicação, inclusive no backoffice. Em 13/10/2026, o conteúdo foi movido para `noscript`: agora só aparece quando o JavaScript está desativado. Com JavaScript ativo, o elemento raiz começa vazio e a aplicação apresenta seu próprio carregamento. Título, descrição, robots.txt e sitemap.xml foram preservados. Esta alteração não deve ser interpretada como conteúdo pré-renderizado para o Google; o catálogo continua dependendo da renderização JavaScript.

Backup deste ajuste: `/home/app33/organic-search-y6vwon6i`. Registro: `docs/records/2026-10-13-organic-search/deployment-loading-fix.json`.
