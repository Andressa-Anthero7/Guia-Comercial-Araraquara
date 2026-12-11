# Duas branches: dev e prod

`dev` contém o código editável e os testes. `prod` contém os arquivos ativos do
host (`api/`, `public/`) e o manifesto com seus hashes. Os arquivos privados de
hospedagem, banco e uploads ficam fora do Git.

As branches antigas foram preservadas em tags `archive/2026-12-11/*`. Um backup
local do diretório e um bundle Git foram criados fora do repositório antes da
reorganização. O snapshot anterior de produção está na tag
`archive/2026-12-11/prod`.

## Publicar

1. Consolidar o trabalho em `dev` e revisar `deployment/release_policy.json`.
   Essa lista define os únicos arquivos da API autorizados para a entrega.
2. O pipeline busca o `host-manifest.json` atual de `prod` automaticamente.
   O deploy recusa alterações no host posteriores à captura. O arquivo
   `deployment/production-baseline.json` registra a captura inicial para auditoria.
3. Em Actions, executar **Production release**, branch `dev`, com uma revisão
   inédita, como `r3`. O pipeline testa Django, migrações, frontend, E2E e
   integração; gera o ZIP, checksum, commit de origem e relação de arquivos.
4. Revisar o artefato e aprovar o ambiente **prod**. As chaves SSH só ficam
   disponíveis ao job após aprovação.
5. O pipeline verifica hashes e destinos, valida o banco, cria backup PostgreSQL
   legível e backup dos arquivos, publica assets antes do índice, aplica migrações
   autorizadas e recarrega exclusivamente a API.
6. Confere as páginas e a API, verifica que `/mapa/` e `/mapa/perto-de-mim/`
   continuam HTTP 404 e captura o host para atualizar a branch `prod`.

O pacote é um delta: somente arquivos ativos do frontend que diferem do host e
arquivos da API explicitamente selecionados. Assets de mapa alterados bloqueiam
a preparação. Funcionalidades locais do mapa não são publicadas.

## Falha e reversão

O deploy grava um journal remoto antes de alterar arquivos. Se a instalação ou
a verificação pública falhar, ele restaura os arquivos de ambas as aplicações e
recarrega a API. A reversão recusa sobrescrever uma alteração posterior feita
por outra pessoa. O resultado fica no artefato `deployment-evidence`, inclusive
quando o job falha.

O banco nunca é substituído automaticamente por um backup antigo. As migrações
0035/0036/0037 são aditivas/compatíveis com o código anterior. Os UUIDs têm
default no banco, além do default Python, para que
o código anterior continue criando registros após uma reversão de arquivos.
O teste de migração verifica inserções com os modelos antigos após o upgrade.
As migrações desta entrega são executadas em uma transação PostgreSQL única e
ensaiadas em um PostgreSQL 14 isolado no CI, incluindo falha simulada e inserções
com o código antigo. O backup PostgreSQL é mantido no host para recuperação
analisada separadamente. Uma falha depois da
verificação, ao atualizar a branch `prod`, exige conferir o host e repetir apenas
o registro, pois a publicação já foi concluída.

`prod` armazena os bytes publicados, incluindo o frontend compilado; o commit
de origem de `dev` fica no registro da entrega. Não se faz merge integral entre
essas duas árvores. Para desenvolver, usa-se sempre `dev`.
