# Portal 2.3.20-r2 ? Cadastro de an?ncios mais claro

## Ajustes

- Explica que o an?ncio principal atualiza o perfil p?blico da empresa quando publicado.
- Explica que Destaque posiciona a empresa na ?rea de destaques e depende de plano pago.
- Simplifica a escolha de m?dia para foto enviada ou v?deo informado por link.
- Remove campos de URL de imagem do cadastro e mostra uma pr?via do card enquanto os dados s?o editados.

## Publica??o e revers?o

- Atualiza??o somente dos arquivos do frontend, sem migra??es nem altera??es no banco.
- O instalador cria backup dos arquivos substitu?dos; configura??o e dados da hospedagem permanecem preservados.
- A rota `/mapa/` deve continuar respondendo HTTP 404 em produ??o.
