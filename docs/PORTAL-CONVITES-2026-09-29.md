# Convites nas vagas do catálogo — versão 2.3.6

## Atualização visual — 2.3.7

Os dois convites agora usam a logomarca oficial (`BrandLogo`), fundo azul da identidade do Guia, detalhes dourados e a tipografia do portal. Os ícones genéricos foram substituídos pela marca; bordas e área de texto seguem os cards do catálogo. A regra de preenchimento e o fluxo de cadastro permanecem os mesmos.

TypeScript, build e conferência visual aprovados. Verificação de grid e abertura do cadastro nas larguras 1440, 800 e 390 pixels. Publicado nos dois destinos pelo instalador existente, com 22 arquivos conferidos e 11 substituídos em cada destino. Backups: `/home/gca-backend/frontend-b3f193f4a113-e6w9kgq0` e `/home/app33/frontend-b3f193f4a113-940vsf7x`. SHA-256: `b3f193f4a113c7c0e1e79a3ea3fa86f7caff59f3b445b3f3492452496d3091d0`.

## Entrega original

Publicado em produção em 29/09/2026. Os espaços restantes da última linha recebem convites distintos: “Seu negócio em destaque aqui” e “Sua empresa aqui”. Ambos abrem o formulário público de cadastro. O texto do destaque orienta a consultar as opções com a equipe, sem prometer ativação automática.

O cálculo acompanha o grid: três colunas a partir de 1024 pixels e duas a partir de 640 pixels. Em uma coluna não há vagas, portanto não se acrescentam convites. Linhas completas, grupos vazios e buscas sem resultados não recebem cards extras. Os convites não entram na contagem de empresas e não criam registros no banco.

Validação: TypeScript e build aprovados. Teste de navegador cobre um a seis anunciantes em cada grupo nas três larguras, linhas completas, busca sem resultado e abertura do cadastro pelos dois convites. O teste existente de envio do cadastro também passou. Inspeção visual e conferência em produção em 1440, 800 e 390 pixels, sem transbordamento horizontal ou erros JavaScript.

Dados atuais em produção: dois destaques e cinco anunciantes comuns; no desktop há um convite em cada grupo. No tablet há um convite apenas no grupo comum. No celular nenhum convite é acrescentado.

Publicação pelo instalador existente nos dois destinos, com 22 arquivos conferidos e 11 alterações por destino. SHA-256: `57aac1bf8f99342817978ffd691f75d91e5b05fb21d802ec83c4157fdb9acccc`. Dados e configurações preservados.

Backups: `/home/gca-backend/frontend-57aac1bf8f99-ra5wc_0j` e `/home/app33/frontend-57aac1bf8f99-5skfdrtm`. Para reverter, seguir o `previous.json` de cada backup e restaurar o HTML por último.

Evidências: `output/backoffice-v2/public-invitations/`. Verificação reproduzível: `deployment/verify_public_invitations.cjs`, com `GCA_LAYOUT_ORIGIN=https://guiacomararaquara.com.br`.
