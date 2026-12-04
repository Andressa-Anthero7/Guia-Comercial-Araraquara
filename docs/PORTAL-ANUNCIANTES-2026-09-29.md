# Portal com foco nos anunciantes — 2.3.5

Publicado em 29/09/2026: cabeçalho de 56 pixels, sem fixação durante a rolagem; ação de divulgação secundária; menu móvel sobreposto sem deslocar o catálogo. Busca com chamada direta e rótulos acessíveis. Categorias compactas, com estado selecionado acessível. Fotos dos cards em proporção 4:3 (preservado o modo de imagem integral), nomes maiores e até duas linhas. Título e contagem do catálogo compartilham espaço quando a largura permite.

Validação: TypeScript, build, cinco cenários existentes de navegador (busca/detalhes, cadastro, erro de API, carregamento e acesso às áreas restritas) e inspeção visual. Conferência do build e de produção em 1440, 390 e 320 pixels, sem transbordamento horizontal ou erro JavaScript; menu móvel e busca/limpeza funcionando. Primeiro card em 308, 352 e 404 pixels do topo, respectivamente.

Publicado pelo instalador `deployment/publish_frontend.py` nos dois destinos: 22 arquivos conferidos e 11 alterados em cada um. Dados e configurações do servidor preservados. SHA-256 do pacote: `04ddafdd58e6fe62ad474e4ac0cc80a9fc436aa349db73731d1a9754baee89ed`.

Backups para reversão conforme `previous.json`, restaurando o HTML por último:

- `/home/gca-backend/frontend-04ddafdd58e6-iutuur2_`
- `/home/app33/frontend-04ddafdd58e6-yjo6c9oj`

Capturas e evidências locais: `output/backoffice-v2/public-layout/`. Verificação reproduzível: `deployment/verify_public_layout.cjs`, com `GCA_LAYOUT_ORIGIN=https://guiacomararaquara.com.br` para produção. Essa entrega ajusta a apresentação do portal; não representa uma auditoria funcional completa de todas as suas áreas.
