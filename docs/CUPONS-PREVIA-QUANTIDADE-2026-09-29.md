# Prévia fiel e quantidade de cupons — 2.3.12

## Entrega

A prévia de criação/edição na área do anunciante utiliza o mesmo componente `VoucherCard` do cupom emitido: marca cadastrada da empresa, marca do Guia, título, descrição, validade, cliente, WhatsApp, código e QR Code. Os dados do cliente são exemplos e a prévia indica **sem validade**. O QR ilustrativo não contém um código aceito no caixa. Alterações na oferta e na empresa selecionada aparecem na prévia.

O campo **Quantidade total** define o limite de emissão da campanha, incluindo unidades já emitidas. Ofertas novas começam com sugestão de 100 unidades, editável. Campo vazio significa quantidade ilimitada. Ofertas existentes permanecem ilimitadas, preservando seu funcionamento; a migração contabiliza os cupons já emitidos.

Na lista de ofertas, o anunciante vê quantidade total, emitidos, disponíveis e resgatados. A confirmação no caixa atualiza os totais. Ofertas esgotadas têm identificação própria; o portal público mostra a disponibilidade e desabilita a emissão quando chega a zero. Cupons válidos já emitidos continuam resgatáveis.

## Controle

- A unidade é reservada na emissão, dentro da mesma transação que cria o cupom individual.
- Atualização condicional atômica impede ultrapassar a quantidade, inclusive com pedidos simultâneos.
- Emissão duplicada rejeitada não consome uma unidade.
- Quantidade não pode ser reduzida abaixo das unidades já emitidas. O banco também aplica essa restrição.
- Formulários não podem modificar o contador de emissão. Gravação de uma instância antiga não sobrescreve o contador.
- Aumentar a quantidade libera novas unidades; resgatar no caixa não repõe estoque.
- Quantidade também disponível no formulário de cupons do backoffice.

## Validação

98 testes do backend aprovados, incluindo 13 testes de resgate/quantidade. Verificada a migração de contagens existentes, emissão até esgotar, duplicidade sem consumo, edição de quantidade e preservação dos cupons já emitidos.

TypeScript, build e dez testes de regressão de cupons, navegação e formulários responsivos aprovados.

Teste integrado com banco SQLite isolado: cadastro da quantidade pelo painel, prévia em 1440/390/320, emissão, indisponibilidade pública ao esgotar, três pedidos HTTP simultâneos para uma unidade (201/409/409), leitura do QR, confirmação e impedimento de reutilização. O QR ilustrativo não é um cupom emitido.

Evidências e registros de publicação em `output/backoffice-v2/coupon-quantity/` e `docs/records/2026-09-29-coupon-quantity/`.

## Publicação

A migração aditiva `core.0020_coupon_issued_count_coupon_quantity` preserva as ofertas e os cupons existentes. O procedimento cria backup consistente do SQLite e dos arquivos antes de instalar e confere configurações por hash. Backups exatos registrados em `api-deployment.json` e `frontend-deployment.json` nas evidências.

Publicação confirmada: quatro arquivos da API e 22 arquivos em cada destino do frontend conferidos. Prévia e quantidade verificadas em produção nos logins `alcantara.barbearia` e `m.espetinhos`, em 1440/390/320 pixels, sem erros de JavaScript nem transbordamento horizontal. Os rascunhos foram descartados sem cadastrar ofertas. A migração e a consistência dos contadores foram conferidas no banco de produção; nesse momento não havia ofertas nem cupons emitidos. Os cenários de emissão e concorrência foram verificados na base isolada.

Em uma eventual reversão, preservar os novos dados e limites: uma versão anterior não aplica o controle de quantidade. Não restaurar um banco antigo sobre emissões posteriores à publicação.
