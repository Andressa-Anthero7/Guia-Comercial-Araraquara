# Landing dos anunciantes — revisão 2.3.9

Nova direção visual após a rejeição da composição 2.3.8: capa escura com imagem ambiente da própria empresa, contraste entre título e fundo, detalhes dourados, arte principal em moldura e conteúdo em painéis claros. Navegação interna para apresentação, serviços, galeria, contato e avaliações, exibindo apenas as seções existentes. As artes, dados e logomarcas dos anunciantes foram preservados.

Adicionado WhatsApp flutuante nas páginas pagas quando houver número cadastrado. O botão circular permanece no canto inferior direito durante a rolagem, abre o mesmo número e mensagem do contato principal e tem nome acessível com a empresa. A pulsação ocorre no contorno a cada 2,8 segundos; o ícone permanece legível. A animação é desativada por `prefers-reduced-motion`. O modal do catálogo não recebe esse botão.

Validação: TypeScript e build aprovados; oito testes existentes de landing, contatos, cupons, avaliações, subdomínios e apresentação móvel aprovados. O novo teste de WhatsApp passou após corrigir a expectativa do número da fixture para incluir o DDI 55 já aplicado pela aplicação. Verificou número, posição fixa, rolagem em três larguras, movimento reduzido e ausência no modal. Não foram enviadas mensagens aos anunciantes.

Publicação pelo instalador existente em ambos os destinos, 22 arquivos conferidos e 11 substituídos por destino. SHA-256 do pacote: `782b2af4efdadf610f7b3302b6db63465d3509f6007997cf20cb525a18007d68`. Dados e configurações preservados.

Backups para reversão conforme `previous.json`, restaurando o HTML por último:

- `/home/gca-backend/frontend-782b2af4efda-_rj0ba6_`
- `/home/app33/frontend-782b2af4efda-ho_fmjsp`

Evidências da publicação: `output/backoffice-v2/paid-landings/refined-239/`. Capturas e verificação dos subdomínios: `deployment/verify_paid_landings.cjs`, em 1440, 390 e 320 pixels.
