# Cupons individuais e resgate no caixa — 2.3.11

Publicado em 29/09/2026 no portal e na área do anunciante.

## Funcionamento

1. Nas ofertas do portal, da página da empresa ou do modal, o visitante escolhe **Garantir meu cupom**.
2. Informa nome, WhatsApp brasileiro com DDD e concorda com o uso desses dados para identificação do cupom. Não é uma autorização de marketing.
3. Recebe um cupom individual com código aleatório de 20 caracteres, QR Code, condições, validade, nome, WhatsApp, logomarca cadastrada da empresa e marca do Guia. Se a empresa não tem logomarca cadastrada, aparece seu nome com ícone.
4. Salva pelo botão **Imprimir / salvar PDF** ou guarda uma captura da tela. Não há envio automático nem verificação por mensagem de WhatsApp.
5. Em **Área do anunciante → Cupons → Resgate no caixa**, o estabelecimento lê o QR pela câmera ou procura pelo código, nome ou WhatsApp.
6. Confere o cliente e a oferta e confirma o resgate. O registro guarda data/hora e usuário responsável. O cupom passa a aparecer como resgatado e não pode ser usado novamente.

O QR abre a seção protegida de cupons e preserva o código durante o login. A leitura não confirma o uso automaticamente. Nome e telefone não são incluídos no QR. Quando a câmera é negada ou indisponível, a busca manual permanece disponível.

## Regras e proteção

- Um cupom por WhatsApp normalizado por oferta, garantido por restrição no banco. O número é autodeclarado, sem OTP; essa regra não comprova a identidade da pessoa.
- Identificador individual aleatório com unicidade no banco. O código genérico antigo permanece identificado como referência da oferta.
- Emissão limitada para visitantes anônimos. O endpoint público não oferece consulta de dados pessoais pelo código.
- Consulta e confirmação exigem anunciante ativo vinculado à empresa. Outro anunciante não recebe os registros nem pode confirmar o uso.
- Atualização condicional atômica impede que duas confirmações consumam o mesmo cupom. A confirmação por POST também exige confirmação explícita e autenticação da sessão.
- Ofertas inativas, futuras, vencidas, de empresas não publicadas ou sem benefício vigente não permitem emissão ou resgate.
- Título, descrição e validade são copiados no momento da emissão. A validade original continua sendo respeitada se a campanha for prorrogada. A disponibilidade atual da oferta também é conferida no caixa.
- Oferta com emissão não pode ser transferida para outra empresa nem excluída pelo backoffice; pode ser desativada. Histórico protegido por relacionamento PROTECT.
- Respostas com dados pessoais usam `Cache-Control: no-store, private`. A consulta retorna até 100 registros recentes, com busca para localizar registros específicos.

## Validação

- 93 testes do backend passaram, incluindo os primeiros oito testes de resgate. Após acrescentar a simulação de concorrência, os nove testes específicos passaram.
- 45 testes do portal verificados: 42 passaram na execução completa; três seletores afetados pela nova seção foram ajustados e os três testes passaram na repetição direcionada.
- Integração com API e banco SQLite isolado passou: emissão, logos, QR decodificado a partir da imagem renderizada, impressão, telas 1440/390/320, preservação do código no login, consulta, confirmação, persistência após recarregar e resposta 409 ao repetir o uso.
- Leitor real ZXing exercitado com fluxo de câmera simulado contendo o QR emitido. Negação da câmera também testada. Isso não substitui o teste de uma câmera física no caixa.
- TypeScript e build aprovados. Dependências QR e câmera instaladas; auditoria npm sem vulnerabilidades no momento da instalação.
- Produção: conferência somente de leitura com sessão temporária de `sol.automotivo`, em 1440/390/320; consulta e controles presentes, sem transbordamento horizontal ou erros JavaScript. Endpoint exige autenticação e devolve cabeçalho de não armazenamento. Sessão de auditoria revogada, perfil e senha conferidos como inalterados.

## Publicação e reversão

Migração aditiva `core.0019_couponvoucher` aplicada. Backup consistente do SQLite criado antes da publicação, sem substituir dados de produção. Arquivos de configuração preservados e conferidos por hash. Seis arquivos da API e 22 arquivos em cada destino do frontend conferidos.

- API e banco: `/home/gca-backend/frontend-f10deb71c9e1-tt8nqyw4`
- Frontend da API: `/home/gca-backend/frontend-2d3848f1c306-r717qr6o`
- Site: `/home/app33/frontend-2d3848f1c306-v3uys71r`

Para reverter o código, restaurar os arquivos registrados em `previous.json` de cada backup e reiniciar o serviço conforme procedimento do projeto. Preservar a nova tabela e eventuais cupons emitidos; não restaurar o banco antigo sobre novos dados de produção.

Evidências em `docs/records/2026-09-29-coupon-redemption/`; pacotes e registros operacionais em `output/backoffice-v2/coupon-redemption/`.
