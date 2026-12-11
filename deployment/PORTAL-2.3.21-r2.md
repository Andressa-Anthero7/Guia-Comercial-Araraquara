# Portal 2.3.21-r2 ? An?ncios com pr?via e rascunho autom?tico

- Remove logomarca e capa do cadastro do an?ncio. A publica??o preserva a identidade visual cadastrada no estabelecimento.
- Mostra o card real da p?gina inicial na pr?via do an?ncio, usando o componente compartilhado com o Guia.
- Salva e atualiza automaticamente um rascunho depois que estabelecimento e t?tulo forem preenchidos.
- A entrega atualiza somente o serializador do an?ncio e os arquivos de frontend alterados; n?o inclui nem altera os arquivos do mapa. N?o h? migra??o.
- O mapa de anunciantes permanece local-only e responde HTTP 404 em produ??o. Backups e revers?o est?o no registro desta vers?o.
