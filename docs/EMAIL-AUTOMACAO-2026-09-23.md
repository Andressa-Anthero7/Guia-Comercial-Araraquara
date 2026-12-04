# Disparos automáticos em produção — 23/09/2026

Captura de eventos e entrega SMTP ativadas na API. Cron instalado a cada minuto, preservando os agendamentos anteriores. O runner usa trava de execução, processa até 100 mensagens por passagem e prepara lembretes uma vez por dia a partir das 09:00 em `America/Sao_Paulo`, sem depender do fuso do cron. Se a execução diária for interrompida, a deduplicação das mensagens permite repetir a preparação.

Antes da ativação, a fila estava vazia e não havia faturas abertas/vencidas. A primeira execução não gerou lembretes. A mensagem de boas-vindas da conta de teste foi enviada automaticamente pelo cron, em uma tentativa, sem erro. Disponibilidade HTTPS e rotas 404 sem depuração passaram após ativar.

## Operação

- Runner: `/home/gca-backend/operations/email_scheduler.py`.
- Controle privado: `/home/gca-backend/.config/gca/email-automation.json` (`events_enabled`, `delivery_enabled`). O settings da hospedagem lê essas opções tanto na API quanto no worker.
- Status: `/home/gca-backend/operations/email-last-run.json`.
- Log: `/home/gca-backend/operations/email.log`, com rotação em 1 MiB e três cópias, sem destinatários, corpos, tokens ou credenciais.
- Registro diário: `/home/gca-backend/operations/email-reminders-date.txt`.
- Backup de settings e crontab: `/home/gca-backend/deploy-backups/email-activation-iz06n_oa`.
- Para interromper envios, definir `delivery_enabled` como `false` no controle; o worker relê a cada execução. Para suspender também captura de eventos na API, definir ambas como `false` e recarregar o uWSGI. Não reprocessar mensagens em estado `sending` sem conferir o provedor.

## Recuperação em conta de teste

Conta isolada criada em produção, sem estabelecimentos vinculados, usando `alytha.corretora.graos+gca-teste@gmail.com` (mesma caixa Gmail autorizada). Senha aleatória e dados de acesso guardados em arquivo privado, ignorado pelo Git. Nenhuma senha de cliente foi alterada.

Pedido realizado pelo navegador no portal público, com resposta HTTP 200 e confirmação apresentada na tela. **Aguardando o link recebido por e-mail para validar sua utilização, rejeição do reuso e login com a senha nova.** Não confundir o teste automatizado anterior em banco temporário com a conclusão desta etapa em produção.

Evidências locais: `output/email-automation/recovery-request.json`, `recovery-request.png` e `scheduler-status.jsonl`. A conta de teste deve ser removida, junto com suas sessões e mensagens de teste, após concluir a validação (`deployment/production_email_test.py`, ação `cleanup`).
