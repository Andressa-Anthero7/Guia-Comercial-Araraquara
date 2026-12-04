# Rotas inexistentes — frontend 2.3.14

## Pendência resolvida

Na validação posterior da versão 2.3.15, em 30/09/2026, `/ba` e `/backoffic` retornaram **HTTP 404** e exibiram a página correta no navegador. Página inicial e acesso ao backoffice continuam funcionando. A configuração já foi efetivada; o relato abaixo documenta o impedimento anterior, agora encerrado. Evidência: `output/backoffice-v2/weather-footer/verification.json`.

Publicado tratamento de caminho desconhecido no React: `/ba` e `/backoffic` apresentam “Página não encontrada”, com logomarca e link para o início. Essas URLs deixam de carregar o conteúdo da página inicial. Adicionada também página estática `404.html` para resposta do servidor.

TypeScript e build aprovados. Publicação registrada em `output/backoffice-v2/portal-404/deployment.json`.

**Pendência de infraestrutura:** o Nginx ainda responde HTTP 200 para esses caminhos. A configuração `deployment/nginx-portal-routes.conf` está instalada em `/srv/app33.2d4f02a0.configr.cloud/etc/nginx/conf.d/gca-portal-routes.conf`, preparada para retornar 404 e servir a página estática. O comando autorizado `sudo /usr/local/bin/cez --reload-service nginx` retorna sucesso e validação sintática, mas as solicitações continuam usando o comportamento anterior. Tentativas por ambas as contas SSH tiveram o mesmo resultado. É necessário efetivar a recarga do Nginx na plataforma Cloudez e verificar novamente os status de `/ba`, `/backoffic`, `/`, `/backoffice/`, `/area-do-anunciante/cupons` e `/api/health/`.

Não considerar o status HTTP 404 concluído enquanto essa verificação não passar. Nenhuma configuração gerenciada `server.conf`, dado, senha ou valor de DEBUG foi alterado nesta entrega.
