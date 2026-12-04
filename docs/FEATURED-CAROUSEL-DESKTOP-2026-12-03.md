# Faixa do carrossel de destaques — 03/12/2026

## Alteração

No desktop/notebook, “Anunciantes em destaque” e o botão “Lista” compartilham uma faixa compacta acima do carrossel. A instrução “Role a página para baixo e veja mais anunciantes.” fica no lado direito dos campos, dentro da faixa azul da busca. A seta é um botão: ao clicar, rola suavemente até a seção dos demais anunciantes.

No celular, a orientação de arraste continua na barra fixa inferior. O texto de desktop orienta a rolagem vertical e aparece somente a partir da largura de notebook.

## Validação

- `npm run build` passou; `node --check` no sidecar e `py_compile` no publicador passaram.
- Em produção, CSS e JS responderam com HTTP 200, sem erros de JavaScript.
- Desktop a 1440 px: a instrução e a seta aparecem à direita dos campos na barra azul; o carrossel começa em y=163 px.
- Notebook a 1024 px: a instrução e a seta também ficam à direita dos campos.
- Clique na seta: a posição foi de y=0 para y=788 e a seção de anunciantes chegou ao topo da tela.
- Celular a 390 px: a orientação de arraste aparece na barra inferior, sem a seta desktop; o botão “Lista” continua visível.
- Capturas: `output/featured-carousel-desktop-2026-12-03/production-desktop-final.png`, `production-laptop-final.png`, `production-mobile-final.png` e `production-after-arrow-click.png`.

## Publicação e reversão

Publicado apenas o HTML com referências versionadas e os dois arquivos do sidecar, nos dois diretórios estáticos documentados pelo projeto. A página conferida foi [guiacomararaquara.com.br](https://guiacomararaquara.com.br/). O registro e os hashes estão em `output/featured-carousel-desktop-2026-12-03/deployment.json`; as medidas de tela estão em `production-verification.json`.

Backups do estado anterior a esta alteração:

- `gca-backend`: `/home/gca-backend/featured-carousel-_hmr3kit`
- `app33`: `/home/app33/featured-carousel-xteb1qk8`

Os arquivos `previous.json` nesses diretórios confirmam que os sidecars não existiam antes. Para reverter toda a alteração, restaure o `index.html` desses backups e remova os dois assets, conforme indicado por `previous.json`. Backups do estado imediatamente anterior à última atualização também foram mantidos em `/home/gca-backend/featured-carousel-rdfqdpiv` e `/home/app33/featured-carousel-smruwg64`.
