# API sem dependência do domínio provisório

## Ocultação da navegação pública

Em 30/09/2026, `/api` e `/api/` passaram a responder 404. Rotas inexistentes sob `/api/` também retornam 404 simples, sem enumerar URLs mesmo com o DEBUG atual. O router não expõe mais um índice e o renderizador HTML navegável do DRF foi removido. Chamadas JSON usadas pela aplicação permanecem disponíveis.

Validado em produção: três cenários 404 sem lista de rotas; saúde e empresas retornando 200 para JSON; recurso administrativo sem autenticação retornando 403; solicitação exclusiva de HTML a recurso da API retornando 406, sem interface navegável. Essa alteração não substitui autenticação nem a futura desativação global de DEBUG.

Publicado frontend 2.3.13 e atualizado o Nginx em produção.

- Endereço público: `https://guiacomararaquara.com.br/api/`.
- O Nginx do site encaminha `/api/` diretamente ao socket Unix já existente do uWSGI, no mesmo servidor. Não depende mais de DNS, TLS ou encaminhamento HTTP pelo domínio provisório da Cloudez.
- Frontend usa `/api/` no domínio principal e nos subdomínios do guia; outros ambientes usam o domínio definitivo como destino. Removida a referência ao domínio provisório do código ativo do frontend.
- Configuração uWSGI inclui o domínio principal e os subdomínios em `DJANGO_ALLOWED_HOSTS`. Arquivos gerenciados `server.conf` da Cloudez não foram alterados.
- Monitoramento e auditoria locais passaram a consultar o domínio definitivo.

Validação: TypeScript e build aprovados. API respondeu pela nova rota; login, consulta autenticada e logout das três contas da equipe aprovados. Navegador registrou seis chamadas de API no portal principal e seis em subdomínio, sem chamadas ao domínio provisório. Banco e `DEBUG` não foram alterados.

Configuração anterior para reversão: `/home/app33/internal-api-6342j30e/api-proxy.conf`. Configuração uWSGI anterior: `/home/gca-backend/deploy-backups/internal-api-hosts-0gzhtsy4/uwsgi.ini`. Publicação do frontend registrada em `output/backoffice-v2/internal-api/deployment.json`.

O endereço provisório continua sendo oferecido pela hospedagem, mas não participa mais do caminho de acesso do site à API. Sua desativação na plataforma é uma operação distinta. Caso a hospedagem regenere o arquivo uWSGI, preservar `DJANGO_ALLOWED_HOSTS` com o domínio principal e `.guiacomararaquara.com.br`.
