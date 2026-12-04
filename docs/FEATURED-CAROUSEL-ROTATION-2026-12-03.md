# Rotação do carrossel de destaques — 03/12/2026

## Causa e correção

Há 42 anunciantes ativos marcados como destaque. A API já limitava o lote inicial a três para poupar tráfego. Como três cards ocupam toda a faixa no desktop, as setas antigas só tentavam rolar a faixa vazia; no celular, era possível deslizar pelo trio, mas não obter anunciantes diferentes.

Agora as setas e a rotação automática de seis segundos solicitam um novo trio balanceado em uma rota compacta, sem carregar a lista comum junto. É possível voltar aos lotes visitados nesta sessão. No celular, o gesto de deslizar continua percorrendo os três cards do lote; ao trocar o lote, a faixa volta ao início. Durante a busca, o botão mostra um indicador e permite tentar novamente se a chamada falhar.

## Validação em produção

- Endpoint novo: `/api/businesses/featured-rotation/` — até três cards, seleção equilibrada por exposição.
- Desktop: faixa inicial com largura rolável igual à visível; avançar buscou outro lote e voltar restaurou o lote anterior.
- Celular (390 px): card de 358 px cabe na faixa sem estourar a página; deslizar moveu 378 px, e setas/rotação automática buscaram outro trio.
- As chamadas do navegador responderam HTTP 200; sem erros de JavaScript.
- O teste da API confirmou seleção estável para o mesmo identificador, novo trio para outro identificador e filtragem vazia; as gravações do teste foram revertidas.
- A publicação front-end não gerou bundle do mapa, que continua fora desta entrega.
- Registro detalhado: `output/featured-carousel-rotation-2026-12-03/production-verification.json` e `deployment.json`.

## Backups

- API: `/home/gca-backend/deploy-backups/featured-carousel-api-1bzhm_4_`
- Backoffice front-end: `/home/gca-backend/frontend-4da850f39a3c-0m75wcx8`
- Site público: `/home/app33/frontend-4da850f39a3c-14vyzaqm`

O backup da API contém apenas `core/views.py`. Os backups front-end guardam os arquivos que foram substituídos; as configurações e os dados da hospedagem não foram alterados.
