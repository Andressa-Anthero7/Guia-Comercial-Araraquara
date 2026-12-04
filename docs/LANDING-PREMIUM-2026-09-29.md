# Páginas dos anunciantes pagos — versão 2.3.8

Redesenho publicado em 29/09/2026 para valorizar os anunciantes pagos. Composição ampla com apresentação e imagem lado a lado no computador; no celular, nome, apresentação e ações de contato precedem a imagem. Identidade visual em tons de papel, verde profundo e detalhes dourados, tipografia ampliada e espaçamento consistente. A marca do Guia fica secundária no cabeçalho.

A imagem principal e as fotos da galeria preservam o conteúdo integral das artes. A logomarca da empresa aparece quando cadastrada. Serviços recebem um bloco próprio; a primeira foto da galeria ocupa largura maior. Cupons, avaliações, horários, localização e contatos mantêm os dados e as ações existentes. Seções sem dados opcionais continuam omitidas. Não foram inventadas fotografias, serviços, avaliações ou promessas comerciais.

O código compartilhado conserva a apresentação do modal do catálogo. A navegação interna “Conheça nossa empresa” não é contabilizada como clique em site externo. A descrição completa permanece disponível em “Sobre o Negócio”, mesmo quando o resumo inicial é limitado visualmente.

## Validação

- TypeScript e build aprovados.
- Oito testes de navegador aprovados: marketing por empresa, subdomínio, prévia, conteúdo/modal, cópia de cupom, envio de avaliação, indisponibilidade das avaliações e layout móvel com dados ausentes.
- Conferência visual com Alcântara Barbearia e M Espetinhos em 1440, 390 e 320 pixels: imagem carregada, contato visível na primeira tela, navegação interna e ausência de transbordamento horizontal.
- O script de auditoria intercepta somente o registro de métricas de visita para não contaminar os indicadores com os acessos automatizados. Nenhuma avaliação, cupom, cadastro ou mensagem externa foi enviado na conferência real.
- As duas empresas reais não possuem galeria adicional cadastrada; galeria, logomarca e serviços foram cobertos também pelos dados do teste de interface.

## Publicação

Instalador existente `deployment/publish_frontend.py`, 22 arquivos conferidos e 11 substituídos em cada destino. Frontend publicado em `gca-backend/backoffice_frontend` e `app33/www`, preservando configurações e banco de dados. Pacote SHA-256 `dcecf0f8cd12d7ccf253ce7c85b60231391f3ae28d59e482bacd1bf14d76883e`.

Backups para reversão segundo o manifesto `previous.json`, restaurando o HTML por último:

- `/home/gca-backend/frontend-dcecf0f8cd12-e1nre96y`
- `/home/app33/frontend-dcecf0f8cd12-6_9osb2e`

Evidências e capturas: `output/backoffice-v2/paid-landings/`. Conferência reproduzível: `deployment/verify_paid_landings.cjs`; para os subdomínios reais, definir `GCA_LAYOUT_ORIGIN=https://guiacomararaquara.com.br`.
