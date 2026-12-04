# Plano de separação de hosts para memória

## Diagnóstico

- O servidor atual (`ip-45-79-2-160.cloudezapp.io`) hospeda as contas `app33`, `gca-backend` e `app330` em aproximadamente 957 MiB de RAM.
- O backend do Guia oscilou entre 290 e 320 MiB de RSS. A otimização do cache produziu alívio após o reload, mas, após chamadas normais da página inicial, o servidor voltou a ter cerca de 66 MiB disponíveis e aproximadamente 530 MiB de swap ocupada. Uma leitura posterior marcou 45 MiB disponíveis e 711 MiB de swap ocupada.
- O banco do Guia tem cerca de 100 MiB. O banco do VerticeFX tem cerca de 10 MiB. O Guia usa PostgreSQL local; o VerticeFX acessa o PostgreSQL do host atual pelo endereço do servidor.
- O frontend do Guia é estático e servido pelo nginx. O maior consumidor residente é o worker do backend do Guia.

## Separação recomendada

Mover o backend e o banco do Guia para um segundo host. Manter `app33` (frontend estático) e `app330` (VerticeFX) no host atual, junto com o banco do VerticeFX. Recomenda-se reservar 2 GiB de RAM para o segundo host para manter margem de crescimento.

O nginx de `app33` passará a encaminhar `/api/` ao novo backend por HTTPS. Assim, o site público mantém o domínio atual e não exige mudança de DNS para os visitantes.

## Migração e reversão

1. Provisionar o segundo host Cloudez com acesso SSH e PostgreSQL.
2. Fazer backup validado do banco do Guia e dos arquivos/configuração ativos; transferir a versão de produção atual do backend, sem incluir outras mudanças locais.
3. Restaurar os cerca de 100 MiB do banco no novo PostgreSQL e validar contagens de dados e endpoints em uma URL de teste.
4. Alterar o proxy de API do nginx em `app33` para o endereço HTTPS do novo backend.
5. Fazer o corte com janela curta para sincronização final do banco; validar `/api/health/`, diretório público, analytics e backoffice.
6. Manter o host antigo e seus backups disponíveis durante a observação. Para reverter, voltar o proxy para o backend antigo e restaurar a base antiga apenas antes de aceitar gravações no novo banco; depois disso, sincronizar os dados de volta antes de reverter.

## Pré-requisito pendente

O ambiente atual não possui ferramenta de provisionamento Cloudez nem credenciais para um segundo host. Os acessos SSH disponíveis apontam para o servidor atual. Para executar a migração, é necessário fornecer um host novo já provisionado (hostname/IP, conta SSH e porta) ou disponibilizar acesso ao painel Cloudez para criá-lo.
