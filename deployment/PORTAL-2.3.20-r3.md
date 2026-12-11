# Portal 2.3.20-r3 ? M?dia por upload

## Ajustes

- O cadastro de an?ncios aceita foto e v?deo enviados do computador, sem campos de URL para m?dia.
- Fotos s?o padronizadas em WebP, com at? 1280 px e otimiza??o de tamanho.
- V?deos MP4/WebM s?o limitados a 8 MB e aparecem na pr?via do card.
- Um an?ncio novo precisa ter uma m?dia enviada para ser salvo.

## Publica??o e revers?o

- Atualiza??o somente dos arquivos do frontend, sem migra??es nem altera??es no banco.
- O instalador cria backup dos arquivos substitu?dos; configura??o e dados da hospedagem permanecem preservados.
- A rota `/mapa/` continua local-only e deve responder HTTP 404 em produ??o.
