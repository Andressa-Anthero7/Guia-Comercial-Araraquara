# FAQ no sistema — versão 2.3.16

Publicado nas duas cópias do frontend em produção.

## Onde acessar

- Guia público: botão FAQ no cabeçalho e link Perguntas frequentes no rodapé, levando à seção `/#faq`.
- Backoffice: menu Ajuda e FAQ, em `/backoffice/gestao/faq`.
- Área do anunciante: menu Ajuda e FAQ, em `/area-do-anunciante/faq`, preservando o controle de sessão e de alterações não salvas da área.

## Conteúdo

12 perguntas para visitantes; 13 para anunciantes; 14 para a equipe de gestão. O admin vê também três perguntas sobre criação de acessos, redefinição de senhas e permissões. Conteúdo explicativo estático, sem dados pessoais ou credenciais; a seleção visual de perguntas não substitui as permissões das APIs.

Busca tolerante a acentos, respostas expansíveis com elementos HTML nativos, contador de resultados e ação de limpar busca quando não há correspondência. O FAQ público não adiciona uma rota que dependa de alteração no Nginx.

## Validação

TypeScript e build aprovados. Em produção, verificados busca, abertura de resposta, resultado vazio e larguras 1440, 768, 390 e 320 px. Login real, rota direta e recarga aprovados para admin, backoffice e ti; sessões de teste encerradas.

A área do anunciante foi validada no frontend publicado com respostas simuladas exclusivamente no navegador. Não foi criado nenhum anunciante no banco de produção. Busca e largura de 320 px aprovadas; nenhum erro JavaScript nos cenários executados.

Script: `deployment/verify_faq.cjs` (senha recebida por variável de ambiente, sem credenciais no arquivo). Publicação e evidências: `output/backoffice-v2/faq/`.

O PDF anterior permanece como documento separado; esta entrega implementa o FAQ nas interfaces do sistema, conforme solicitado.
