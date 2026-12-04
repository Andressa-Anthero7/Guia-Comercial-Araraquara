# Foco inicial da pagina de eventos

Ao abrir /eventos/, posicionar a janela no topo durante a montagem e apos o
carregamento dos dados. Focar o titulo com preventScroll para orientar tambem
navegacao por teclado. Isso evita que restauracao de rolagem e ancoragem no FAQ
mantenham a primeira visualizacao no fim da pagina. Rolagem manual apos a carga
continua disponivel. O foco aguarda a remocao do atributo inert pelo overlay
de carregamento, observado sem polling, e desconecta apos posicionar.

Validacao: TypeScript, build e oito testes de eventos, incluindo carga atrasada,
rolagem ao FAQ durante a carga e recarga depois de rolar. Producao: acesso direto,
recarga e viewport mobile; registros em records/2026-10-15-events-focus/.

Publicacao: python deployment/publish_events_focus.py.
Reversao: python deployment/publish_events_focus.py --rollback.
Somente arquivos estaticos, com backups preservados e sem alteracoes no banco.
