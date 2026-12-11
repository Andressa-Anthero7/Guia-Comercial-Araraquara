# Portal 2.3.18 — Redes Sociais

## Mídias Sociais

- Hub de gestão no backoffice para os canais oficiais do Guia.
- Controles compartilhados de exibição dos ícones do Facebook e Instagram.
- Edição do perfil do Instagram e upload da capa de compartilhamento.
- A capa é servida pela API e incluída em `og:image` no HTML inicial da página do Guia.
- A nova área recebe o selo **Novo** e a identificação do backoffice mostra `2.3.18 · Redes Sociais`.
- Integrações OAuth, publicação e métricas de redes sociais continuam planejadas, sem credenciais armazenadas nesta versão.

## Dados e reversão

- A migração `0029_guide_social_media_settings` cria uma configuração global inicial; não altera registros de clientes.
- A migração `0029` depende de `0028_featured_directory_rotation`, que já estava aplicada em produção no preflight da release.
- O instalador faz backup PostgreSQL e dos arquivos da aplicação antes de aplicar os arquivos e migrações.
- A reversão restaura os arquivos da aplicação; o backup PostgreSQL permanece disponível para recuperação dos dados.
- A rota pública do mapa de anunciantes deve continuar retornando HTTP 404 em produção.
