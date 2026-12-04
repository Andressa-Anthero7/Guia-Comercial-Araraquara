# Ajuste da imagem nos cards de anunciantes — 03/12/2026

## Alteração

Publicado `business-card-image-priority-v1.css` nas páginas pública e de backoffice. As capas dos cards regulares passaram da proporção 4:3 para 19:20. No carrossel de destaques em desktop, a altura da capa passou a variar entre 232 e 250 px.

Para acomodar a imagem, o conteúdo ficou mais compacto: título e descrição usam fonte menor, com espaçamentos reduzidos; os botões e ícones ficam mais próximos do texto. No desktop dos destaques, o nome do anunciante usa 14 px e a descrição 11 px.

## Validação em produção

Verificado no site público em desktop (1440 px) e celular (390 px). Imagens carregaram e não houve erros de JavaScript.

| Viewport | Capa antes | Capa depois | Card antes | Card depois |
| --- | ---: | ---: | ---: | ---: |
| Desktop | 390 × 216 px | 390 × 250 px | 392 × 386 px | 392 × 414 px |
| Celular | 356 × 334 px | 356 × 375 px | 358 × 526 px | 358 × 547 px |

Capturas visuais da validação: `output/card-image-priority-1440.png` e `output/card-image-priority-390.png`.

## Publicação e reversão

Publicado pelo script `deployment/publish_business_card_clean.py`. Em ambas as hospedagens, os únicos arquivos alterados foram o novo CSS e `index.html`; os assets existentes foram verificados pelo hash do pacote.

- Backoffice: backup `/home/gca-backend/business-card-17be79f46cb8-3afuqljg`
- Site público: backup `/home/app33/business-card-17be79f46cb8-xnhzira8`
- Registro e hash do pacote: `output/card-image-priority-2026-12-03/deployment.json`

Para reverter, restaurar de cada backup os arquivos registrados em `previous.json` e remover o CSS novo se ele não existia antes. Não houve publicação de código do mapa de anunciantes.
