# Revisão da área do anunciante — SOL — 29/09/2026

Escopo solicitado: revisar `https://guiacomararaquara.com.br/area-do-anunciante` com a conta `sol.automotivo`, com a mesma abordagem de navegação, edição, persistência e permissões aplicada ao backoffice. Versão **2.3.4 publicada em produção**.

## Conta e preservação dos dados

A conta real está ativa e vinculada à SOL CENTRO TÉCNICO AUTOMOTIVO. Possui um estabelecimento gratuito, um anúncio em revisão e nenhum cupom, contrato ou cobrança. O acesso de auditoria usou uma sessão temporária da própria conta, criada no servidor com validade de uma hora e revogada no encerramento. A senha não foi consultada nem substituída. Não houve teste de login com a senha atual de produção.

Em produção, foram percorridas as seis seções em 1440 e 390 pixels, com recarregamento em cada endereço. Também foram verificados rascunho/cancelamento, busca sem resultados e limpeza dos filtros, abertura dos editores, restrição de cupons do plano gratuito, recusa de acesso administrativo e logout. O JSON completo do portal foi comparado antes e depois, sem alterações. Nenhuma oferta, cobrança, mensagem externa ou alteração de conteúdo foi criada na conta real.

As gravações usam uma cópia dos dados empresariais e do anúncio da SOL em SQLite temporário, com credencial exclusivamente local. Para cobrir funcionalidades ausentes na conta real, essa base acrescenta uma empresa paga, contrato e quatro cobranças. Essa preparação não muda o plano da SOL em produção. Arquivos privados e capturas ficam em `output/backoffice-v2/sol-audit/`, ignorado pelo Git.

## Cobertura

| Seção / fluxo | Verificação |
| --- | --- |
| Visão geral | Navegação real, contagens, estados vazios e responsividade; em base isolada, total aberto de R$ 150 e uma cobrança vencida, excluindo pagas/canceladas. |
| Estabelecimentos | Editor real e descarte seguro; em base isolada, descrição, complemento, telefone separado do WhatsApp, troca da capa e persistência após recarga. A integração existente cobre adicionar e remover galeria. |
| Anúncios | Editor e estado real; em base isolada, alteração de título/chamada, envio à revisão, persistência e filtro por status. |
| Cupons | Bloqueio real do plano gratuito; em base isolada, criação com validade, edição, desativação e filtro. Testes de interface cobrem plano sem benefício e distinção entre expiração e indisponibilidade. |
| Financeiro | Estado vazio real; em base isolada, valores abertos/vencidos/pagos, filtro e detalhes da cobrança, fechamento por Escape. Testes de interface cobrem composição do valor e foco do diálogo. |
| Cadastro | Abertura real; em base isolada, edição do responsável, gravação e recarga. Testes de interface cobrem erro de gravação e preservação do rascunho. |
| Sessão e permissões | Sessão, recarga, bloqueio administrativo e logout em produção. Login, perda de cookies e novo login em base isolada; tentativa de editar outra empresa retorna 404, e alteração de plano/status pelo anunciante é ignorada. |

O portal permite editar estabelecimentos/anúncios já vinculados, criar/editar/desativar cupons habilitados pelo plano e consultar o financeiro. Criação/vínculo de empresas, aprovação de anúncios, contratos e lançamentos financeiros continuam sob gestão do backoffice. Pagamento on-line não faz parte desse fluxo; a interface informa essa limitação.

## Correções

1. **Elegibilidade para criar cupons:** a interface verificava apenas a indicação de plano pago, mesmo quando o contrato vigente não incluía cupons. Agora também respeita `benefits.includes_coupons`, mantendo a edição dos cupons existentes para permitir desativá-los.
2. **Filtro de cupons:** ofertas ativas sem validade pública e sem data vencida eram classificadas como expiradas pelo filtro, embora o selo mostrasse indisponibilidade. Selo e filtro agora compartilham a mesma regra, com opção “Indisponível”.

## Validação

- 85 testes da API aprovados.
- 40 cenários distintos de interface aprovados no resultado consolidado: 39 na primeira rodada e o restante na repetição. Uma requisição de imagem ficava pendente no fim do teste de domínio; o teste agora espera o encerramento dos interceptadores. Esse cenário foi repetido e aprovado.
- Quatro cenários de integração com API real aprovados no resultado consolidado: cadastro público/fotos/avaliação, contato legado, sessão/galeria/cadastro e revisão completa da cópia da SOL. A primeira rodada excedeu o tempo de espera em dois carregamentos sob concorrência; ambos passaram na repetição com espera explícita e execução isolada.
- Verificação TypeScript e compilação de produção aprovadas.
- Auditoria real com a SOL: seis seções em dois tamanhos de tela, sem erro JavaScript, sem transbordamento horizontal e com dados preservados.

Scripts: `deployment/run_sol_audit.py` (produção, sessão temporária e limpeza em finally), `frontend/integration/sol-advertiser.spec.ts` (cópia isolada), `backend/seed_sol_audit.py` (preparação opcional da base descartável).

## Publicação e limites

A publicação usa `deployment/publish_advertiser_release.py`, que reutiliza o instalador existente: cópias de segurança dos arquivos substituídos, instalação de assets antes do HTML e conferência de conteúdo. A alteração funcional é somente no frontend; não exige migração nem alteração de configuração do servidor.

Publicação concluída em `gca-backend/backoffice_frontend` e `app33/www`: 22 arquivos conferidos e 10 substituídos em cada destino. Pacote SHA-256 `c8e950c233226b29d5db1c9b9c7d66372a4c1fbc851c41f451bd1a029fc8474d`. O HTML público da área e o JavaScript do portal responderam HTTP 200 e coincidiram byte a byte com a compilação local.

Cópias para reversão:

- `/home/gca-backend/frontend-c8e950c23322-7kac9648`
- `/home/app33/frontend-c8e950c23322-qzcw1fi9`

Para reverter, restaurar os arquivos conforme `previous.json` de cada cópia, com o HTML por último; remover somente arquivos novos indicados nesse manifesto. Não restaurar banco de dados, pois esta publicação não o alterou.

Recuperação por e-mail mantém a pendência de conferir recebimento e troca de senha a partir de uma caixa postal real. PostgreSQL, tags/marketing e DEBUG permanecem nas etapas previamente combinadas. Esta revisão não transforma estados vazios da SOL em comprovação de gravação em produção: as gravações foram verificadas em base isolada, conforme a tabela.

Confer?ncia ap?s a publica??o conclu?da ?s 21:17 de 29/09 (America/Sao_Paulo): seis se??es nos dois tamanhos de tela, logout e compara??o dos dados aprovados. A sess?o tempor?ria foi removida e a senha permaneceu igual. Evid?ncias sem credenciais: [produ??o](records/2026-09-29-advertiser/production.json), [limpeza](records/2026-09-29-advertiser/cleanup.json), [publica??o](records/2026-09-29-advertiser/deployment.json) e [valida??o](records/2026-09-29-advertiser/validation.json).
