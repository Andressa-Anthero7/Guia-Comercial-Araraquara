# Imagens dos eventos

Causa: os eventos publicados tinham image_url vazio e uma imagem valida em
gallery_images. O componente tentava carregar src vazio como capa.

Correcao: selecionar a primeira imagem disponivel entre capa e galeria, eliminar
duplicatas e tentar a proxima em caso de erro. Sem imagens validas, mostrar um
estado neutro. Cartazes usam object-contain para preservar o conteudo inteiro;
miniaturas exibem somente imagens adicionais.

Validacao: TypeScript, build Vite e sete testes Playwright de eventos, incluindo
capa vazia, capa quebrada e ausencia de imagens. Verificacao em producao mede
naturalWidth das capas e ausencia de overflow mobile; registros e capturas em
records/2026-10-15-event-images/.

Publicacao: python deployment/publish_event_images.py.
Reversao: python deployment/publish_event_images.py --rollback.
Somente arquivos estaticos publicados, com backups; sem alteracao de dados.
