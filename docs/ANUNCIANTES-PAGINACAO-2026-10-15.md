# Paginacao e destaques da pagina inicial

Lista comum paginada em 12 anunciantes. Controles com botoes de 44px, numeros
no desktop e contador compacto no celular. Trocar pagina foca o titulo da lista;
consulta, bairro e categoria reiniciam a paginacao. A ultima pagina e limitada
ao total disponivel. Convites preenchem apenas vagas restantes.

Com busca vazia, anunciantes comuns recebem uma ordem aleatoria por visita. Os
destaques exibem um lote de ate tres anunciantes, escolhido entre os que tiveram
menos oportunidades de destaque nos ultimos 30 dias. Empates sao sorteados.
O lote fica estavel durante a visita e a paginacao; uma nova visita gera outro
lote. A distribuicao registra oportunidades agregadas, sem identificar visitantes.
Com texto na busca, aplicamos os filtros antes de escolher o lote de destaques.

Destaques em carrossel com um card no celular, dois no tablet e tres no desktop,
rolagem por toque, setas e pausa. Avanco a cada seis segundos, com retorno ao
inicio ao atingir o fim. Pausa durante interacao com mouse/teclado e em abas
ocultas. Movimento reduzido desliga o avanco automatico. Os cards e links
existentes permanecem; convites de destaque ficam no fim da faixa.

Validacoes: TypeScript, build Vite, testes de lote equilibrado, estabilidade entre
paginas e nova selecao por visita, paginacao sem duplicatas ou perdas, busca,
carrossel, pausa, movimento reduzido, layout mobile e regressao de filtros/convites.

Publicacao: python deployment/publish_directory_carousel.py.
Reversao: python deployment/publish_directory_carousel.py --rollback.
Backups e verificacao de producao em records/2026-10-15-directory-carousel-v2/.
Somente arquivos estaticos, sem alteracao de dados ou configuracao da hospedagem.

Primeira publicacao revertida automaticamente por restaurar a pagina anterior
ao limpar a busca. A versao v2 reinicia o estado da paginacao a cada filtro;
o teste cobre pesquisa iniciada a partir da pagina 2. Registros anteriores
foram preservados.
