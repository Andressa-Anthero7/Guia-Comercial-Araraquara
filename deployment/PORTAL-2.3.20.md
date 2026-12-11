# Portal 2.3.20 — Hub de Redes Sociais

## Ajustes

- Publica o build atual do localhost para o backoffice, incluindo o hub funcional de Redes Sociais.
- Remove da página de entrada o script legado que alterava a seção de publicações por fora do React.
- Atualiza a identificação do backoffice para `2.3.20 · Hub de Redes Sociais`.
- Não altera o schema nem os dados do banco.

## Publicação e reversão

- Pacote de frontend aplicado nas raízes do backoffice e do site público, com backup dos arquivos substituídos.
- Configurações da hospedagem e banco de dados preservados.
- A rota do mapa de anunciantes permanece local-only e deve responder HTTP 404 em produção.
