# Avaliações, push e Visão Geral — versão 2.3.3

**Publicada e verificada em produção em 29/09/2026.** Esta entrega amplia o escopo anterior: Avaliações agora foram exercitadas em produção, o push passou por envio e recebimento reais em um perfil isolado do Chrome, e os indicadores e atalhos da Visão Geral foram conferidos.

## Avaliações

Cadastro, edição de texto/nota, aprovação, retirada da aprovação e exclusão passaram com API real e no backoffice publicado. O teste local confirmou que apenas a avaliação aprovada aparece publicamente, atualiza a nota e a contagem da empresa e desaparece quando sua aprovação é retirada. Em produção, a empresa temporária permaneceu inativa, sem expor conteúdo de teste ao público.

A notificação de nova avaliação abre diretamente seu formulário. Foi validado o registro da leitura pelo usuário, com isolamento entre contas. Falhas de rede, inscrições expiradas e falhas de criptografia tratadas pelo remetente não interrompem o salvamento da avaliação.

## Push

- `pywebpush 2.3.0` já estava instalado, tanto localmente quanto na hospedagem. Chaves VAPID existentes foram preservadas; não foi necessária nova instalação nem geração de chaves.
- Corrigida a reinscrição de um dispositivo existente: a validação de unicidade impedia o comportamento de atualização previsto pelo cadastro.
- O sino confirma a inscrição também no servidor ao recarregar. A permissão do navegador, sozinha, não é apresentada como inscrição concluída.
- Adicionados **Enviar teste** e **Desativar neste dispositivo**. O teste só alcança uma inscrição ativa da própria conta e tem limite de requisições.
- Envios se restringem a contas administrativas ativas, têm tempo limite e desativam inscrições expiradas quando o provedor retorna 404/410. Erros não registram chaves ou endpoints nos logs.
- O service worker trata mensagens em texto, mantém os cliques no domínio do site e abre o formulário correto.

**Teste real:** um perfil separado do Google Chrome, com conta temporária de produção, registrou a inscrição, recebeu o envio do provedor e apresentou a notificação na lista retornada pelo navegador (`getNotifications`). A desativação foi exercitada em seguida. Nenhum push sintético ou interceptação de rede foi usado nesse teste. [Evidência do Chrome](records/2026-09-29-push/chrome-push.json).

Também foi enviado um teste solicitado à inscrição previamente existente do `admin`: uma mensagem aceita pelo provedor, sem erro. A confirmação visual no perfil habitual do responsável é separada do recebimento comprovado no perfil automatizado.

Para usar: abrir o backoffice em Chrome/Edge, recarregar, clicar no sino, escolher **Ativar notificações neste dispositivo**, permitir no navegador e usar **Enviar teste**. O estado e as permissões são próprios de cada navegador/dispositivo.

## Visão Geral

Corrigido **Empresas publicadas**: antes contava todos os cadastros com situação ativa, mesmo quando o anúncio principal pausado ou fora da vigência impedia a publicação. Agora consulta o catálogo efetivamente público.

Conferidos empresas publicadas/pagas, totais a receber e em atraso, pendências de cadastro, moderação de avaliações, anúncios em revisão e cobranças vencidas. Os cenários incluíram cobrança aberta futura, aberta vencida, explicitamente vencida, paga e cancelada. Pagas e canceladas não entram nos valores a receber.

Exercitados atualização do painel, cartões de indicadores, atalhos das pendências, cadastro guiado, liberação de empresa e criação de cobrança. Os 13 cartões de “Todos os módulos” também foram abertos e conferidos. Uma atualização com erro retira os indicadores antigos e permite tentar novamente, evitando apresentá-los como atuais; o cenário de falha e nova tentativa passou.

## Validação e preservação

- 85 testes Django aprovados; 19 cenários de interface aprovados (17 na rodada inicial e dois complementares da Visão Geral); dois testes do service worker aprovados; TypeScript e build aprovados.
- Fluxo de avaliações/notificações/painel aprovado com banco temporário e repetido em produção. A primeira preparação de dados por API não incluía o cabeçalho Referer exigido em HTTPS; o teste foi corrigido, preservando a proteção CSRF da aplicação.
- Limpeza de dados/sessões/inscrições temporários concluída. Comparação de registros existentes, incluindo relacionamentos: nenhuma alteração; nenhuma linha adicional restante nas tabelas comparadas. [Avaliações/painel](records/2026-09-29-push/reviews-cleanup.json), [Chrome/push](records/2026-09-29-push/chrome-cleanup.json).
- Backoffice, saúde da API, service worker e ícone responderam por HTTPS. O service worker servido corresponde byte a byte à versão publicada. [Verificação pública](records/2026-09-29-push/public.json).

## Publicação e reversão

Publicados cinco arquivos da API e o frontend nas contas `gca-backend` e `app33`. Assets instalados antes do índice; todos os arquivos do pacote conferidos. Settings, `.env` e configuração uWSGI foram comparados e preservados. Sem migrações de banco.

[Manifesto de publicação](records/2026-09-29-push/deployment.json). Backups:

- API: `/home/gca-backend/frontend-ccf06cb7d48f-5ykspfmh`.
- Frontend da API: `/home/gca-backend/frontend-ee9f327685cb-nllhe8kz`.
- Frontend público: `/home/app33/frontend-ee9f327685cb-vwzvjtha`.

Para reverter, usar `previous.json` de cada backup para restaurar os arquivos substituídos e retirar somente arquivos que o manifesto identifica como novos; restaurar o índice depois dos assets e recarregar a API. Preservar o banco e gravações posteriores. Os backups SQLite da auditoria são salvaguardas, não devem sobrescrever dados novos.

PostgreSQL, tags/marketing e recuperação de senha por e-mail continuam em seus escopos anteriores. DEBUG foi mantido para a etapa final solicitada, sem alteração nesta entrega. Push Android/iPhone e publicação de aplicativo em loja não foram homologados por um teste no Chrome de computador.

Referências técnicas: [PushManager e permissão do navegador](https://developer.mozilla.org/en-US/docs/Web/API/PushManager/subscribe), [biblioteca pywebpush](https://github.com/web-push-libs/pywebpush).
