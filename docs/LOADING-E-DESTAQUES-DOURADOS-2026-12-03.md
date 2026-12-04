# Ajuste do loading e da cor dos destaques

O loading agora continua visível enquanto a página ainda apresenta um estado de
carregamento, inclusive depois que o cabeçalho e a estrutura do diretório já
apareceram. Quando os dados chegam, o loading fecha e libera a interação.
Se o carregamento passar de 30 segundos, a tela oferece recarregar.

O card destacado voltou ao fundo marfim e à borda dourada, incluindo o estado de
hover. Uma regra do CSS do card estava substituindo essas cores por branco e
cinza.

Validação em produção: atrasei a resposta do diretório em 2,2 segundos. O loading
continuou visível e o conteúdo ficou ocupado durante a espera; depois, o loading
fechou, a página ficou interativa e o card mostrou a cor dourada. Não houve erros
JavaScript.

Arquivos publicados: `page-loading-v2.js` e o CSS do card, com cache busting no
link existente. O site principal e o host do backend receberam os arquivos.
Backups reversíveis:

- `/home/app33/business-card-869488ee5533-dlhw8jba`
- `/home/gca-backend/business-card-869488ee5533-yxb3sya2`

Registro de publicação: `output/featured-gold-loading-2026-12-03/deployment.json`.
