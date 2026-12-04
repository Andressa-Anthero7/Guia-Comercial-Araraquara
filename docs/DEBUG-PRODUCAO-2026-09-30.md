# DEBUG desativado em produção

Em 30/09/2026, por autorização do responsável, a configuração efetiva passou a `DEBUG=False`. O settings passou a ler `DJANGO_DEBUG`, com padrão falso. O `.env` privado da hospedagem e o ambiente do uWSGI foram configurados com `DJANGO_DEBUG=false`; os processos web foram reiniciados.

Verificações após a publicação:

- Django confirmou `DEBUG=False` e PostgreSQL ativo.
- Site principal, API e dois subdomínios responderam 200 com HTTPS válido.
- Login, consulta autenticada e logout funcionaram para `admin`, `backoffice` e `ti`.
- Rota inexistente da API retornou 404 sem listagem técnica.
- Rota inexistente no acesso direto ao backend retornou a página 404 genérica do Django, sem a página de diagnóstico. Essa verificação adicional evita confundir o 404 personalizado da API com a desativação global de DEBUG.

Configurações anteriores guardadas em `/home/gca-backend/deploy-backups/debug-disabled-zt1wfz51`. Nenhuma mudança de dados ou senha nesta operação.

Restauração de backup em banco isolado e cópia externa continuam pendentes operacionais, conforme o registro de implantação do PostgreSQL.
