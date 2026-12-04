# Rotacao automatica em dispositivos touch

Causa: touchstart ligava a pausa permanente e eventos de mouse/foco sintetizados
pelo toque podiam manter o estado de interacao ativo.

Correcao: pausa temporaria somente enquanto o dedo esta na tela; touchend e
touchcancel retomam a contagem. Hover exige mouse e dispositivo com hover;
foco interrompe a rotacao apenas para navegacao por teclado (:focus-visible).
O botao Pausar continua explicito e persistente ate Retomar. Preservados o
intervalo de seis segundos, movimento reduzido e pausa em abas ocultas.

Validacao: TypeScript, build e testes de diretorio com contexto Chromium mobile
realmente touch (hasTouch/isMobile). Cobre inicio automatico, toque nas setas,
fim do gesto, pausa explicita e retomada. Producao: registros em
records/2026-10-15-carousel-mobile-auto/.
Publicacao: python deployment/publish_carousel_mobile_auto.py.
Reversao: python deployment/publish_carousel_mobile_auto.py --rollback.
Somente arquivos estaticos com backups; nenhum dado alterado.
