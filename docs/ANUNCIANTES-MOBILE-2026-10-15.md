# Ajustes mobile da listagem

Abaixo de 640px: seis anunciantes comuns por pagina, comandos abaixo da faixa
de destaques, botao Pesquisar anunciantes antes do paginador e acesso a eventos
e feiras abaixo dele. O botao de pesquisa retorna e foca o campo da pesquisa
principal. Desktop mantem 12 por pagina e controles acima do carrossel.
Trocar o breakpoint reinicia a pagina, mantendo o sorteio da visita.

Validacao: TypeScript, build e testes de paginacao/carrossel, incluindo contagem
de seis cards, posicao dos controles/botao/link, foco da pesquisa e acesso a
eventos. Verificacao em producao e capturas em records/2026-10-15-directory-mobile/.
Publicar: python deployment/publish_directory_mobile.py.
Reverter: python deployment/publish_directory_mobile.py --rollback.
Somente arquivos estaticos, com backups; sem alteracao de dados.
