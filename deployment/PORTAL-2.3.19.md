# Portal 2.3.19 — Mídias Sociais no padrão ERP

## Ajustes

- A tela de Mídias Sociais agora segue a linguagem operacional do backoffice: painéis e cabeçalhos padrão, tipografia compacta, controles alinhados e destaque azul compartilhado com os demais módulos.
- O selo **Novo** do menu lateral passa a usar o tratamento visual do ERP.
- Mantidos os controles de canais, edição do perfil do Instagram e upload da imagem Open Graph.
- A folha de estilos do backoffice recebe identificador de versão para atualizar o cache do navegador.

## Publicação e reversão

- Release de interface, sem novas migrações de banco de dados.
- A publicação mantém backups PostgreSQL e dos arquivos da aplicação, preserva configurações da hospedagem e valida que o mapa de anunciantes siga local-only (HTTP 404 em produção).
