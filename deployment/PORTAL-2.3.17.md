# Portal 2.3.17 — backend e frontend

Pacote do estado atual do portal, da API e do frontend. Inclui as rotas e os recursos de mapa, analytics do anunciante e do guia, perfil de audiência, vídeos, cupons, eventos, busca orgânica, notificações push, recuperação de conta e ajustes transacionais de e-mail.

Inclui as migrações `0019` a `0027` para cupons, eventos, métricas, visitas ao guia, vídeos e pesquisas de audiência. Em produção, todas essas migrações já constam aplicadas; a instalação deve confirmar que não há pendências antes de encerrar.

O instalador atualiza somente os arquivos listados no manifesto. Preservar `project/settings.py`, `.env`, configurações da hospedagem e dados do banco. Fazer backup de arquivos e PostgreSQL antes da instalação. Caso a validação falhe, restaurar os arquivos a partir do backup da instalação; avaliar qualquer reversão do banco separadamente.

## Validação da entrega

Executar `manage.py check`, conferir o estado das migrações e validar páginas públicas, backoffice, área do anunciante e endpoints novos em produção após recarregar a API.
