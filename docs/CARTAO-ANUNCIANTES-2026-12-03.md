# Cartão de anunciantes — 03/12/2026

O cartão mantém a descrição em até duas linhas e não exibe as tags; elas continuam no cadastro para busca e filtros. “Novo anunciante” aparece inline ao lado do nome.

WhatsApp (conversa direta), Facebook (compartilhar) e copiar link ficam na mesma linha do CTA **Ver mais**. Instagram e TikTok foram removidos porque não há integração web direta confiável. O CTA abre a página do anunciante ou o perfil em modal. A abertura já gera o evento de visualização do analytics; não adicionamos outro evento ao clique para evitar duplicidade.

A imagem acompanha o arredondamento dos cantos superiores do cartão e teve a altura ampliada em 25%: no desktop, a imagem do carrossel passou de 172,8 para 216 px e uma imagem 4:3 de lista passou de 292,5 para 365,6 px. Em celular, a imagem de 267 px passou a 333,75 px.

## Publicação

Foram publicados `business-card-clean-20261204-v3.css` e a referência correspondente no `index.html`. O script JavaScript v2 existente foi preservado; o bundle principal e as demais configurações não foram alterados.

Destinos: `app33/www` e `gca-backend/www/backoffice_frontend`.

SHA-256 do pacote: `a771adbbed4b2a04c266c2670913d38dbe672a2d43fa8b766434229d6e874134`.

Backups da publicação atual:

- `/home/app33/business-card-a771adbbed4b-8xmblfa7`
- `/home/gca-backend/business-card-a771adbbed4b-zc4i07c0`

Eles contêm `previous.json` e `installation.json` para reverter o CSS e o HTML. Os backups da publicação inicial, caso seja preciso remover toda a extensão, são:

- `/home/app33/business-card-c0cfc7a74e42-aide0exq`
- `/home/gca-backend/business-card-c0cfc7a74e42-re9p_oiy`

## Verificação

- `npm run lint` e `npm run build` passaram.
- Em 1440 px, a imagem do carrossel passou de 172,8 para 216 px; a imagem de lista passou de 292,5 para 365,6 px. Em 390 px, a imagem passou de 267 para 333,75 px.
- Os cantos da imagem e do cartão têm o mesmo raio. O asset CSS respondeu HTTP 200; não houve erros JavaScript ou rolagem horizontal.
