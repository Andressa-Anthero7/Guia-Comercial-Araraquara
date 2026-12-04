# Mapa de endereço e marcador da landing — 03/12/2026

O mapa da página da empresa usa a coordenada geocodificada do endereço e zoom inicial 15. Exibe um marcador circular com a logomarca da empresa; quando não há logomarca, usa a imagem de capa e, como último recurso, as iniciais. O link “Ver no Google Maps” continua usando o endereço, bairro, cidade e CEP, sem acrescentar o nome comercial à busca.

## Validação

- `npm run build` passou.
- A verificação Playwright da landing e do modal passou (1 teste).
- `npm run build` passou e a verificação Playwright da landing e do modal passou (1 teste).
- Em `https://malara.guiacomararaquara.com.br/#landing-contact`, o marcador da Malara apareceu com a imagem da empresa, sobre o mapa centrado no endereço em Araraquara. Não houve erros de JavaScript.
- Evidências: `output/business-location-map-icon-2026-12-03/production-verification.json` e `output/business-location-map-icon-2026-12-03/production-map.png`.

## Publicação e reversão

Publicado somente o arquivo `assets/business-location-map-v2.js` e a referência no `index.html`, nas duas raízes estáticas usadas pelo projeto. API, banco de dados e configurações não foram alterados.

- Frontend público `app33`: backup `/home/app33/business-location-map-yjer3dop`.
- Frontend servido pelo backend: backup `/home/gca-backend/business-location-map-7um6j04g`.
- Registro da publicação: `output/business-location-map-icon-2026-12-03/deployment.json`.

Para reverter, restaure o `index.html` de cada backup e remova `assets/business-location-map-v2.js`; `previous.json` confirma que o asset não existia antes da publicação.
