# Portal público — versão 2.3.10

Publicado em 29/09/2026, após aprovação da landing page 2.3.9.

- Removido o botão Backoffice do cabeçalho da index e do menu móvel. O endereço `/backoffice/` continua disponível.
- Busca de anunciantes aceita acentos e espaços nas extremidades, serviços e nome da categoria.
- Cupons públicos confirmam a cópia somente após sucesso, informam falha e permitem nova tentativa. Validade mantém o dia cadastrado; ausência de cupons tem mensagem própria.
- Eventos sem texto de programação usam a data cadastrada no fuso de São Paulo.
- Busca de telefones aceita acentos e números formatados.

Validação: TypeScript e build aprovados; 42 testes existentes do portal e três novos testes de busca, cupom e evento aprovados. Os novos testes usam APIs simuladas. Verificação no site real em 1440, 390 e 320 pixels confirmou ausência do botão Backoffice, ausência de transbordamento horizontal e login pelo endereço direto, sem erros JavaScript.

Publicação: 22 arquivos conferidos em cada hospedagem. Dados e configurações preservados. Artefatos e evidência em `output/backoffice-v2/public-2310/`.

Backups para reversão:

- Backend: `/home/gca-backend/frontend-d30153c09f01-g4lqkuxb`
- Site: `/home/app33/frontend-d30153c09f01-xan8lbd9`

Este registro cobre esta publicação e não declara concluída toda a revisão funcional do portal público.
