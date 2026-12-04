# Clima e crédito no rodapé — versão 2.3.15

Publicado no domínio principal e na cópia do frontend do backend.

- Última linha do rodapé: “Desenvolvido por Alytha Labs — tecnologia personalizada para empresa.”
- Cabeçalho com temperatura atual, descrição em português e previsão de mínima/máxima do dia para Araraquara, consultadas em `https://wttr.in/Araraquara?format=j1&lang=pt`.
- Consulta ao abrir, atualização a cada 15 minutos enquanto a página está visível e nova consulta ao retornar à aba quando o intervalo tiver expirado. Sem solicitação de geolocalização do visitante.
- Link para a fonte e horário da consulta, no fuso de São Paulo. Tempo limite de 10 segundos; falha ou dados inválidos exibem indisponibilidade, sem manter valores antigos como atuais.
- Integração baseada no formato JSON documentado pelo projeto: https://github.com/chubin/wttr.in. A disponibilidade depende do serviço externo.

Validações: TypeScript e build aprovados; dados reais recebidos no navegador; estado de indisponibilidade testado bloqueando a fonte; rodapé conferido; cabeçalho sem transbordamento em 1440, 768, 390 e 320 px; sem erros JavaScript. `/ba` e `/backoffic` confirmados com HTTP 404 e acesso correto ao backoffice preservado.

Publicação e evidências em `output/backoffice-v2/weather-footer/`. Script reproduzível: `deployment/verify_weather_footer.cjs`.

Entrega visual concluída. Continuam como tarefas operacionais a troca das senhas iniciais pela equipe, o teste completo de restauração em banco isolado e a cópia externa dos backups. Esta entrega não altera essas pendências nem os dados do banco.
